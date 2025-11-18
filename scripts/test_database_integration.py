"""Test the full extraction pipeline including database storage."""
import asyncio
import uuid
from pathlib import Path
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ted.database.session import AsyncSessionLocal, init_db
from ted.database.models import User, ExtractionRequest, PageData, CostRecord, Metric, RequestStatus
from ted.services.textract_service import TextractService
from ted.services.databricks_llm_service import DatabricksLLMService
from ted.workflows.extraction_graph import ExtractionWorkflow
from ted.config import settings

async def setup_test_user() -> User:
    """Create a test user if it doesn't exist."""
    async with AsyncSessionLocal() as session:
        # Check if test user exists
        result = await session.execute(select(User).filter(User.username == "test_user"))
        user = result.scalars().first()
        
        if not user:
            user = User(
                id=uuid.uuid4(),
                username="test_user",
                email="test@example.com",
                api_key=f"test_key_{uuid.uuid4().hex}",
                is_active=True,
                rate_limit_per_hour=1000,
            )
            session.add(user)
            await session.commit()
            await session.refresh(user)
            print(f"Created test user: {user.username} (ID: {user.id}")
        else:
            print(f"Using existing test user: {user.username} (ID: {user.id}")
            
        return user

async def run_extraction_with_db(file_path: Path, enable_llm: bool = True) -> dict:
    """Run extraction and save results to database."""
    # Initialize services
    textract_service = TextractService()
    llm_service = DatabricksLLMService()
    workflow = ExtractionWorkflow(textract_service, llm_service)
    
    # Create a test user
    user = await setup_test_user()
    
    # Generate unique IDs
    request_id = uuid.uuid4()
    correlation_id = f"test_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
    
    # Create a temporary copy of the file
    temp_dir = Path(settings.temp_storage_path)
    temp_dir.mkdir(parents=True, exist_ok=True)
    temp_file = temp_dir / f"test_{file_path.name}"
    
    # Copy the file
    with open(file_path, "rb") as src, open(temp_file, "wb") as dst:
        dst.write(src.read())
    
    try:
        # Create database session
        async with AsyncSessionLocal() as db:
            # Create extraction request
            request = ExtractionRequest(
                id=request_id,
                user_id=user.id,
                correlation_id=correlation_id,
                filename=file_path.name,
                file_type=file_path.suffix.lstrip(".").lower(),
                file_size=file_path.stat().st_size,
                temp_file_path=str(temp_file),
                status=RequestStatus.PENDING.value,
                created_at=datetime.utcnow(),
                started_at=datetime.utcnow(),
            )
            
            db.add(request)
            await db.commit()
            
            # Run the workflow
            result = await workflow.run(
                request_id=str(request_id),
                user_id=str(user.id),
                correlation_id=correlation_id,
                file_path=str(temp_file),
                filename=file_path.name,
                file_type=file_path.suffix.lstrip(".").lower(),
                db_session=db,
                enable_llm_enrichment=enable_llm
            )
            
            # Update request status
            request = await db.get(ExtractionRequest, request_id)
            if request:
                request.status = result["status"]
                request.completed_at = datetime.utcnow()
                request.processing_time_seconds = result.get("processing_time")
                request.total_cost_usd = result.get("total_cost")
                request.extracted_text = result.get("extracted_text")
                
                if result.get("errors"):
                    request.error_message = "; ".join(result["errors"])
                
                await db.commit()
                
                # Fetch related data
                pages = (await db.execute(
                    select(PageData).where(PageData.request_id == request_id)
                )).scalars().all()
                
                costs = (await db.execute(
                    select(CostRecord).where(CostRecord.request_id == request_id)
                )).scalars().all()
                
                return {
                    "status": "success",
                    "request_id": str(request_id),
                    "user_id": str(user.id),
                    "correlation_id": correlation_id,
                    "extracted_text": request.extracted_text,
                    "total_pages": request.total_pages,
                    "processing_time": request.processing_time_seconds,
                    "total_cost": request.total_cost_usd,
                    "status": request.status,
                    "error": request.error_message,
                    "pages_processed": len(pages),
                    "cost_records": len(costs)
                }
            else:
                return {
                    "status": "error",
                    "error": "Failed to retrieve request after processing",
                    "request_id": str(request_id),
                    "correlation_id": correlation_id,
                }
                
    except Exception as e:
        return {
            "status": "error",
            "error": str(e),
            "request_id": str(request_id),
            "correlation_id": correlation_id,
        }
    
    finally:
        # Clean up temp file
        if temp_file.exists():
            temp_file.unlink()

async def main():
    """Run the test."""
    # Initialize database
    init_db()
    
    # Test with sample file
    sample_file = Path("sample_data/image-based-pdf-sample.pdf")
    if not sample_file.exists():
        print(f"Error: Sample file not found at {sample_file}. Please ensure you're running from the project root.")
        return
    
    print(f"Running extraction test with file: {sample_file}")
    result = await run_extraction_with_db(sample_file, enable_llm=True)
    
    print("\n=== Extraction Results ===")
    print(f"Status: {result['status']}")
    if result['status'] == 'success':
        print(f"Request ID: {result['request_id']}")
        print(f"User ID: {result['user_id']}")
        print(f"Correlation ID: {result['correlation_id']}")
        print(f"Pages: {result.get('total_pages', 'N/A')} (processed: {result.get('pages_processed', 0)})")
        print(f"Processing Time: {result.get('processing_time', 0):.2f}s")
        print(f"Total Cost: ${result.get('total_cost', 0):.4f} (records: {result.get('cost_records', 0)})")
        print(f"Status: {result.get('status', 'unknown')}")
        
        if result.get('extracted_text'):
            print("\nExtracted Text (first 500 chars):")
            print(result['extracted_text'][:500] + "...")
    else:
        print(f"Error: {result.get('error', 'Unknown error')}")

if __name__ == "__main__":
    asyncio.run(main())
