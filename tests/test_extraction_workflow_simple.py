"""Simplified tests for the extraction workflow."""
import pytest
from unittest.mock import AsyncMock, MagicMock
from pathlib import Path
from uuid import uuid4

# Mock services
class MockTextractService:
    async def extract_text(self, file_bytes: bytes, file_type: str) -> dict:
        return {
            "text": "Sample extracted text.",
            "confidence": 0.95,
            "blocks": [],
            "page_number": 1
        }

class MockLLMService:
    async def enrich_text(self, text: str, **kwargs) -> dict:
        return {
            "enriched_text": f"Enriched: {text}",
            "entities": [{"type": "TEST", "text": "test", "confidence": 0.95}]
        }

# Test: Basic workflow test
@pytest.mark.asyncio
async def test_basic_workflow(tmp_path):
    """Test the basic extraction workflow with a simple document."""
    from ted.workflows.extraction_graph import ExtractionWorkflow
    
    # Create a simple PDF file
    test_pdf = tmp_path / "test.pdf"
    test_pdf.write_bytes(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")  # Minimal PDF header
    
    # Initialize workflow with mock services
    workflow = ExtractionWorkflow(
        textract_service=MockTextractService(),
        llm_service=MockLLMService()
    )
    
    # Mock database session
    mock_db = MagicMock()
    mock_db.get = AsyncMock(return_value=MagicMock(status="PENDING"))
    
    # Run extraction
    result = await workflow.run(
        request_id=str(uuid4()),
        user_id=str(uuid4()),
        correlation_id="test-simple",
        file_path=str(test_pdf),
        filename=test_pdf.name,
        file_type="application/pdf",
        db_session=mock_db,
        enable_llm_enrichment=True
    )
    
    # Basic assertions
    assert "request_id" in result
    assert "status" in result
    assert "extracted_text" in result
    assert result["total_pages"] > 0

# Run with: pytest tests/test_extraction_workflow_simple.py -v -s
