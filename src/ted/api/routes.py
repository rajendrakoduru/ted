"""FastAPI routes for TED."""

import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

import aiofiles
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, Form
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ted import __version__
from ted.api import schemas
from ted.config import settings
from ted.database.models import CostRecord, ExtractionRequest, PageData, User
from ted.database.session import get_db
from ted.services.databricks_llm_service import DatabricksLLMService
from ted.services.textract_service import TextractService
from ted.utils.logging import get_logger, set_correlation_id
from ted.workflows.extraction_graph import ExtractionWorkflow

logger = get_logger(__name__)

router = APIRouter()

# Initialize services
textract_service = TextractService()
llm_service = DatabricksLLMService()
extraction_workflow = ExtractionWorkflow(textract_service, llm_service)


@router.post("/extract", response_model=schemas.ExtractionResponse)
async def extract_document(
    file: UploadFile = File(...),
    username: Optional[str] = Form(default=None),
    enable_llm_enrichment: bool = Form(default=True),
    db: AsyncSession = Depends(get_db),
) -> schemas.ExtractionResponse:
    """Extract text from uploaded document."""
    correlation_id = set_correlation_id()

    logger.info(
        f"Received extraction request for file: {file.filename}",
        extra={"file_name": file.filename, "username": username},
    )

    try:
        # Get or create user by username
        if username:
            # Try to find user by username
            result = await db.execute(select(User).where(User.username == username))
            user = result.scalar_one_or_none()
            if not user:
                # Create new user if not exists
                user = User(
                    username=username,
                    email=f"{username}@example.com",
                    api_key=f"api_key_{uuid.uuid4().hex[:16]}",
                    is_active=True
                )
                db.add(user)
                await db.commit()
                await db.refresh(user)
        else:
            # Create anonymous user
            user = User(username=f"anonymous_{uuid.uuid4().hex[:8]}")
            db.add(user)
            await db.commit()
            await db.refresh(user)

        # Determine file type
        file_ext = Path(file.filename or "document").suffix.lower().lstrip(".")
        if file_ext not in ["pdf", "png", "jpg", "jpeg", "tiff", "bmp"]:
            raise HTTPException(
                status_code=400, detail=f"Unsupported file type: {file_ext}"
            )

        # Save uploaded file temporarily
        temp_dir = Path(settings.temp_storage_path)
        temp_dir.mkdir(parents=True, exist_ok=True)

        temp_file_path = temp_dir / f"{uuid.uuid4().hex}_{file.filename}"

        async with aiofiles.open(temp_file_path, "wb") as f:
            content = await file.read()
            await f.write(content)

        file_size = len(content)

        # Create extraction request record
        request_id = uuid.uuid4()
        extraction_request = ExtractionRequest(
            id=request_id,
            user_id=user.id,
            correlation_id=correlation_id,
            filename=file.filename or "document",
            file_type=file_ext,
            file_size=file_size,
            temp_file_path=str(temp_file_path),
            status="pending",
        )

        # Get the user ID before committing the transaction
        user_id = str(user.id)
        
        db.add(extraction_request)
        await db.commit()

        # Start extraction workflow asynchronously (fire and forget)
        import asyncio

        asyncio.create_task(
            _run_extraction(
                str(request_id),
                user_id,  # Use the pre-fetched user ID
                correlation_id,
                str(temp_file_path),
                file.filename or "document",
                file_ext,
                enable_llm_enrichment,
            )
        )

        return schemas.ExtractionResponse(
            request_id=str(request_id),
            correlation_id=correlation_id,
            status="pending",
            message="Extraction request accepted and processing",
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing extraction request: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.get("/status/{request_id}", response_model=schemas.ExtractionStatus)
async def get_extraction_status(
    request_id: str, db: AsyncSession = Depends(get_db)
) -> schemas.ExtractionStatus:
    """Get status of extraction request."""
    try:
        request = await db.get(ExtractionRequest, uuid.UUID(request_id))
        if not request:
            raise HTTPException(status_code=404, detail="Request not found")

        # Count processed pages
        result = await db.execute(
            select(func.count(PageData.id)).where(PageData.request_id == request.id)
        )
        pages_processed = result.scalar() or 0

        return schemas.ExtractionStatus(
            request_id=str(request.id),
            correlation_id=request.correlation_id,
            status=request.status,
            filename=request.filename,
            total_pages=request.total_pages,
            pages_processed=pages_processed,
            processing_time_seconds=request.processing_time_seconds,
            total_cost_usd=request.total_cost_usd,
            created_at=request.created_at,
            started_at=request.started_at,
            completed_at=request.completed_at,
            error_message=request.error_message,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving status: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/result/{request_id}", response_model=schemas.ExtractionResult)
async def get_extraction_result(
    request_id: str, include_pages: bool = False, db: AsyncSession = Depends(get_db)
) -> schemas.ExtractionResult:
    """Get result of completed extraction."""
    try:
        request = await db.get(ExtractionRequest, uuid.UUID(request_id))
        if not request:
            raise HTTPException(status_code=404, detail="Request not found")

        if request.status != "completed":
            raise HTTPException(
                status_code=400, detail=f"Request not completed. Status: {request.status}"
            )

        # Get pages if requested
        pages_data = []
        if include_pages:
            result = await db.execute(
                select(PageData)
                .where(PageData.request_id == request.id)
                .order_by(PageData.page_number)
            )
            pages = result.scalars().all()

            pages_data = [
                {
                    "page_number": page.page_number,
                    "raw_text": page.raw_text,
                    "enriched_text": page.enriched_text,
                    "confidence": page.ocr_confidence,
                    "ocr_time": page.ocr_time_seconds,
                    "llm_time": page.llm_time_seconds,
                }
                for page in pages
            ]

        return schemas.ExtractionResult(
            request_id=str(request.id),
            correlation_id=request.correlation_id,
            status=request.status,
            filename=request.filename,
            total_pages=request.total_pages or 0,
            extracted_text=request.extracted_text or "",
            metadata=request.metadata,
            pages=pages_data,
            processing_time_seconds=request.processing_time_seconds or 0.0,
            total_cost_usd=request.total_cost_usd or 0.0,
            created_at=request.created_at,
            completed_at=request.completed_at,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving result: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/costs/{user_id}", response_model=schemas.CostSummary)
async def get_user_costs(user_id: str, db: AsyncSession = Depends(get_db)) -> schemas.CostSummary:
    """Get cost summary for a user."""
    try:
        user = await db.get(User, uuid.UUID(user_id))
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        # Get total costs
        result = await db.execute(
            select(
                func.count(CostRecord.id).label("count"),
                func.sum(CostRecord.cost_usd).label("total_cost"),
                func.sum(
                    func.case((CostRecord.service_type == "textract", CostRecord.cost_usd), else_=0)
                ).label("textract_cost"),
                func.sum(
                    func.case(
                        (CostRecord.service_type == "databricks_llm", CostRecord.cost_usd), else_=0
                    )
                ).label("llm_cost"),
                func.min(CostRecord.created_at).label("min_date"),
                func.max(CostRecord.created_at).label("max_date"),
            ).where(CostRecord.user_id == user.id)
        )

        row = result.one()

        # Get total pages processed
        page_result = await db.execute(
            select(func.count(PageData.id)).where(
                PageData.request_id.in_(
                    select(ExtractionRequest.id).where(ExtractionRequest.user_id == user.id)
                )
            )
        )
        total_pages = page_result.scalar() or 0

        # Get total requests
        request_result = await db.execute(
            select(func.count(ExtractionRequest.id)).where(ExtractionRequest.user_id == user.id)
        )
        total_requests = request_result.scalar() or 0

        return schemas.CostSummary(
            user_id=str(user.id),
            total_requests=total_requests,
            total_cost_usd=float(row.total_cost or 0.0),
            textract_cost_usd=float(row.textract_cost or 0.0),
            llm_cost_usd=float(row.llm_cost or 0.0),
            total_pages=total_pages,
            date_range={
                "start": row.min_date.isoformat() if row.min_date else None,
                "end": row.max_date.isoformat() if row.max_date else None,
            },
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving costs: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health", response_model=schemas.HealthResponse)
async def health_check() -> schemas.HealthResponse:
    """Health check endpoint."""
    return schemas.HealthResponse(
        status="healthy",
        version=__version__,
        timestamp=datetime.utcnow(),
        services={
            "textract": "operational",
            "databricks_llm": "operational",
            "database": "operational",
        },
    )


async def _run_extraction(
    request_id: str,
    user_id: str,
    correlation_id: str,
    file_path: str,
    filename: str,
    file_type: str,
    enable_llm_enrichment: bool,
) -> None:
    """Run extraction workflow in background."""
    from ted.database.session import AsyncSessionLocal

    set_correlation_id(correlation_id)

    async with AsyncSessionLocal() as db:
        try:
            # Update started_at timestamp
            request = await db.get(ExtractionRequest, uuid.UUID(request_id))
            if request:
                request.started_at = datetime.utcnow()
                await db.commit()

            # Run workflow
            result = await extraction_workflow.run(
                request_id=request_id,
                user_id=user_id,
                correlation_id=correlation_id,
                file_path=file_path,
                filename=filename,
                file_type=file_type,
                db_session=db,
                enable_llm_enrichment=enable_llm_enrichment,
            )

            # Update completed_at timestamp
            request = await db.get(ExtractionRequest, uuid.UUID(request_id))
            if request:
                request.completed_at = datetime.utcnow()
                await db.commit()

            logger.info(
                f"Extraction workflow completed: {result['status']}",
                extra={"request_id": request_id, "result": result},
            )

        except Exception as e:
            logger.error(f"Error in extraction workflow: {e}", exc_info=True)

            # Update request with error
            try:
                request = await db.get(ExtractionRequest, uuid.UUID(request_id))
                if request:
                    request.status = "failed"
                    request.error_message = str(e)
                    request.completed_at = datetime.utcnow()
                    await db.commit()
            except Exception as db_error:
                logger.error(f"Error updating request status: {db_error}")

