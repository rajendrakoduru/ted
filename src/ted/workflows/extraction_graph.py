"""LangGraph workflow for document extraction."""

import asyncio
import os
import uuid
from pathlib import Path
from typing import Any, Annotated, TypedDict

import fitz  # PyMuPDF
from langchain_core.runnables import RunnableConfig
from langgraph.graph import StateGraph, END
from langgraph.graph.state import CompiledStateGraph
from PIL import Image
from sqlalchemy.ext.asyncio import AsyncSession

from ted.config import settings
from ted.database.models import ExtractionRequest, PageData, RequestStatus
from ted.services.databricks_llm_service import DatabricksLLMService
from ted.services.textract_service import TextractService
from ted.utils.cost_tracker import CostTracker
from ted.utils.logging import get_logger

logger = get_logger(__name__)


class ExtractionState(TypedDict):
    """State for the extraction workflow."""

    # Request info
    request_id: str
    user_id: str
    correlation_id: str

    # Document info
    file_path: str
    filename: str
    file_type: str
    total_pages: int

    # Processing state
    current_page: int
    pages_processed: int
    pages_data: list[dict[str, Any]]
    enable_llm_enrichment: bool

    # Services
    textract_service: Any  # TextractService instance
    llm_service: Any  # DatabricksLLMService instance
    cost_tracker: Any  # CostTracker instance
    db_session: Any  # AsyncSession instance

    # Results
    extracted_text: str
    total_cost: float
    processing_time: float

    # Error handling
    errors: list[str]
    status: str


class ExtractionWorkflow:
    """LangGraph workflow for document extraction."""

    def __init__(
        self,
        textract_service: TextractService,
        llm_service: DatabricksLLMService,
    ):
        """Initialize extraction workflow."""
        self.textract_service = textract_service
        self.llm_service = llm_service
        self.graph = self._build_graph()

    def _build_graph(self) -> CompiledStateGraph:
        """Build the LangGraph workflow."""
        workflow = StateGraph(ExtractionState)

        # Define nodes
        workflow.add_node("initialize", self._initialize)
        workflow.add_node("split_pages", self._split_pages)
        workflow.add_node("process_page", self._process_page)
        workflow.add_node("aggregate_results", self._aggregate_results)
        workflow.add_node("finalize", self._finalize)
        workflow.add_node("handle_error", self._handle_error)

        # Define edges
        workflow.set_entry_point("initialize")
        workflow.add_edge("initialize", "split_pages")
        workflow.add_edge("split_pages", "process_page")

        # Conditional edge: continue processing or aggregate
        workflow.add_conditional_edges(
            "process_page",
            self._should_continue_processing,
            {
                "continue": "process_page",
                "aggregate": "aggregate_results",
                "error": "handle_error",
            },
        )

        workflow.add_edge("aggregate_results", "finalize")
        workflow.add_edge("handle_error", "finalize")
        workflow.add_edge("finalize", END)

        return workflow.compile()

    async def _initialize(self, state: ExtractionState) -> ExtractionState:
        """Initialize the extraction workflow."""
        logger.info(
            f"Initializing extraction for request {state['request_id']}",
            extra={"request_id": state["request_id"], "filename": state["filename"]},
        )

        state["current_page"] = 0
        state["pages_processed"] = 0
        state["pages_data"] = []
        state["extracted_text"] = ""
        state["total_cost"] = 0.0
        state["processing_time"] = 0.0
        state["errors"] = []
        state["status"] = RequestStatus.PROCESSING.value

        # Update database
        db_session: AsyncSession = state["db_session"]
        request = await db_session.get(ExtractionRequest, uuid.UUID(state["request_id"]))
        if request:
            request.status = RequestStatus.PROCESSING.value
            await db_session.commit()

        return state

    async def _split_pages(self, state: ExtractionState) -> ExtractionState:
        """Split document into pages."""
        logger.info(f"Splitting document: {state['filename']}")

        file_path = state["file_path"]
        file_type = state["file_type"]

        try:
            if file_type == "pdf":
                # Open PDF and count pages
                doc = fitz.open(file_path)
                state["total_pages"] = len(doc)
                doc.close()

                logger.info(f"PDF has {state['total_pages']} pages")

            elif file_type in ["png", "jpg", "jpeg", "tiff", "bmp"]:
                # Single image file
                state["total_pages"] = 1
                logger.info("Processing single image file")

            else:
                raise ValueError(f"Unsupported file type: {file_type}")

            # Update database
            db_session: AsyncSession = state["db_session"]
            request = await db_session.get(ExtractionRequest, uuid.UUID(state["request_id"]))
            if request:
                request.total_pages = state["total_pages"]
                await db_session.commit()

        except Exception as e:
            logger.error(f"Error splitting document: {e}")
            state["errors"].append(f"Split error: {str(e)}")
            state["status"] = "error"

        return state

    async def _process_page(self, state: ExtractionState) -> ExtractionState:
        """Process a single page through OCR and LLM."""
        page_num = state["current_page"]
        logger.info(
            f"Processing page {page_num + 1}/{state['total_pages']}",
            extra={"page": page_num + 1, "total": state["total_pages"]},
        )

        try:
            # Extract page as image
            image_bytes = await self._extract_page_image(
                state["file_path"], page_num, state["file_type"]
            )

            # OCR with Textract
            ocr_result = await self.textract_service.extract_text_from_image(
                image_bytes, page_num + 1
            )

            # Record Textract cost
            cost_tracker: CostTracker = state["cost_tracker"]
            await cost_tracker.record_textract_cost(
                pages=1,
                cost_per_page=settings.textract_cost_per_page,
                metadata={"page": page_num + 1, "confidence": ocr_result["confidence"]},
            )

            # LLM enrichment (optional)
            if state.get("enable_llm_enrichment", True):
                llm_result = await self.llm_service.enrich_text(
                    raw_text=ocr_result["raw_text"],
                    page_number=page_num + 1,
                    context={"filename": state["filename"]},
                )

                # Record LLM cost
                estimated_tokens = llm_result.get("estimated_tokens", 0)
                await cost_tracker.record_llm_cost(
                    tokens=estimated_tokens,
                    cost_per_1k_tokens=settings.databricks_llm_cost_per_1k_tokens,
                    metadata={"page": page_num + 1},
                )
            else:
                llm_result = {
                    "enriched_text": ocr_result.get("raw_text", ""),
                    "processing_time": 0.0,
                    "estimated_tokens": 0,
                    "raw_llm_response": None,
                }

            # Store page data
            page_data = {
                "page_number": page_num + 1,
                "raw_text": ocr_result["raw_text"],
                "enriched_text": llm_result["enriched_text"],
                "ocr_confidence": ocr_result["confidence"],
                "ocr_time": ocr_result.get("processing_time", 0),
                "llm_time": llm_result.get("processing_time", 0),
                "textract_response": ocr_result.get("textract_response"),
                "llm_response": llm_result.get("raw_llm_response"),
                "bounding_boxes": ocr_result.get("bounding_boxes"),
                "tables": ocr_result.get("tables"),
                "forms": ocr_result.get("forms"),
            }

            state["pages_data"].append(page_data)

            # Save to database
            await self._save_page_data(state, page_data)

            # Update counters
            state["current_page"] += 1
            state["pages_processed"] += 1

            logger.info(
                f"Page {page_num + 1} processed successfully",
                extra={"page": page_num + 1, "confidence": ocr_result["confidence"]},
            )

        except Exception as e:
            logger.error(f"Error processing page {page_num + 1}: {e}")
            state["errors"].append(f"Page {page_num + 1} error: {str(e)}")

        return state

    async def _aggregate_results(self, state: ExtractionState) -> ExtractionState:
        """Aggregate results from all pages."""
        logger.info("Aggregating results from all pages")

        try:
            # Concatenate all enriched text
            all_text = []
            for page_data in state["pages_data"]:
                enriched = page_data.get("enriched_text", page_data.get("raw_text", ""))
                all_text.append(f"--- Page {page_data['page_number']} ---\n{enriched}\n")

            state["extracted_text"] = "\n".join(all_text)

            # Calculate total cost
            cost_tracker: CostTracker = state["cost_tracker"]
            state["total_cost"] = await cost_tracker.get_total_cost()

            # Calculate total processing time
            total_time = sum(
                page["ocr_time"] + page["llm_time"] for page in state["pages_data"]
            )
            state["processing_time"] = total_time

            logger.info(
                f"Aggregation complete: {state['pages_processed']} pages, "
                f"${state['total_cost']:.4f}, {total_time:.2f}s"
            )

        except Exception as e:
            logger.error(f"Error aggregating results: {e}")
            state["errors"].append(f"Aggregation error: {str(e)}")
            state["status"] = "error"

        return state

    async def _finalize(self, state: ExtractionState) -> ExtractionState:
        """Finalize the extraction workflow."""
        logger.info(f"Finalizing extraction for request {state['request_id']}")

        try:
            # Update database with final results
            db_session: AsyncSession = state["db_session"]
            request = await db_session.get(ExtractionRequest, uuid.UUID(state["request_id"]))

            if request:
                if state["errors"]:
                    request.status = RequestStatus.FAILED.value
                    request.error_message = "; ".join(state["errors"])
                else:
                    request.status = RequestStatus.COMPLETED.value
                    request.extracted_text = state["extracted_text"]

                request.total_cost_usd = state["total_cost"]
                request.processing_time_seconds = state["processing_time"]

                await db_session.commit()

            # Cleanup temp files
            if settings.cleanup_temp_files and os.path.exists(state["file_path"]):
                os.remove(state["file_path"])
                logger.info(f"Cleaned up temp file: {state['file_path']}")

            state["status"] = (
                RequestStatus.COMPLETED.value if not state["errors"] else RequestStatus.FAILED.value
            )

        except Exception as e:
            logger.error(f"Error finalizing: {e}")
            state["errors"].append(f"Finalization error: {str(e)}")
            state["status"] = RequestStatus.FAILED.value

        return state

    async def _handle_error(self, state: ExtractionState) -> ExtractionState:
        """Handle errors in the workflow."""
        logger.error(
            f"Handling errors for request {state['request_id']}: {state['errors']}",
            extra={"request_id": state["request_id"], "errors": state["errors"]},
        )

        state["status"] = RequestStatus.FAILED.value
        return state

    def _should_continue_processing(self, state: ExtractionState) -> str:
        """Determine if should continue processing pages."""
        if state.get("status") == "error":
            return "error"

        if state["current_page"] < state["total_pages"]:
            return "continue"

        return "aggregate"

    async def _extract_page_image(
        self, file_path: str, page_num: int, file_type: str
    ) -> bytes:
        """Extract a single page as image bytes."""
        if file_type == "pdf":
            # Extract page from PDF
            doc = fitz.open(file_path)
            page = doc[page_num]

            # Render page to image at 300 DPI
            pix = page.get_pixmap(matrix=fitz.Matrix(300 / 72, 300 / 72))
            image_bytes = pix.tobytes("png")

            doc.close()
            return image_bytes

        elif file_type in ["png", "jpg", "jpeg", "tiff", "bmp"]:
            # Read image file
            with open(file_path, "rb") as f:
                return f.read()

        else:
            raise ValueError(f"Unsupported file type: {file_type}")

    async def _save_page_data(self, state: ExtractionState, page_data: dict[str, Any]) -> None:
        """Save page data to database."""
        db_session: AsyncSession = state["db_session"]

        page_record = PageData(
            request_id=uuid.UUID(state["request_id"]),
            page_number=page_data["page_number"],
            raw_text=page_data["raw_text"],
            enriched_text=page_data["enriched_text"],
            ocr_confidence=page_data["ocr_confidence"],
            textract_response=page_data.get("textract_response"),
            llm_response=page_data.get("llm_response"),
            bounding_boxes=page_data.get("bounding_boxes"),
            tables=page_data.get("tables"),
            forms=page_data.get("forms"),
            ocr_time_seconds=page_data.get("ocr_time"),
            llm_time_seconds=page_data.get("llm_time"),
        )

        db_session.add(page_record)
        await db_session.commit()

    async def run(
        self,
        request_id: str,
        user_id: str,
        correlation_id: str,
        file_path: str,
        filename: str,
        file_type: str,
        db_session: AsyncSession,
        enable_llm_enrichment: bool = True,
    ) -> dict[str, Any]:
        """Run the extraction workflow."""
        # Initialize cost tracker
        cost_tracker = CostTracker(db_session, uuid.UUID(user_id), uuid.UUID(request_id))

        # Build initial state
        initial_state: ExtractionState = {
            "request_id": request_id,
            "user_id": user_id,
            "correlation_id": correlation_id,
            "file_path": file_path,
            "filename": filename,
            "file_type": file_type,
            "total_pages": 0,
            "current_page": 0,
            "pages_processed": 0,
            "pages_data": [],
            "enable_llm_enrichment": enable_llm_enrichment,
            "textract_service": self.textract_service,
            "llm_service": self.llm_service,
            "cost_tracker": cost_tracker,
            "db_session": db_session,
            "extracted_text": "",
            "total_cost": 0.0,
            "processing_time": 0.0,
            "errors": [],
            "status": RequestStatus.PENDING.value,
        }

        # Run the graph
        final_state = await self.graph.ainvoke(initial_state)

        # Return results
        return {
            "request_id": final_state["request_id"],
            "status": final_state["status"],
            "extracted_text": final_state["extracted_text"],
            "total_pages": final_state["total_pages"],
            "pages_processed": final_state["pages_processed"],
            "total_cost": final_state["total_cost"],
            "processing_time": final_state["processing_time"],
            "errors": final_state["errors"],
        }

