import pytest
from pathlib import Path
from fastapi.testclient import TestClient

from ted.main import app

# Test configuration
TEST_API_KEY = "test_key_1234567890abcdef"
TEST_FILE = "test.pdf"

# Create test client
@pytest.fixture
def test_client():
    """Create a test client."""
    return TestClient(app)

def create_test_pdf():
    """Create a simple test PDF file if it doesn't exist."""
    from fpdf import FPDF
    
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font('Arial', 'B', 16)
    pdf.cell(40, 10, 'Test Document')
    pdf.output(TEST_FILE)
    return True

# Test cases
def test_extract_document(test_client):
    """Test document extraction."""
    # Create a test PDF file if it doesn't exist
    test_file = Path(TEST_FILE)
    if not test_file.exists():
        create_test_pdf()

    # Test the extraction endpoint
    with open(test_file, "rb") as f:
        files = {"file": (test_file.name, f, "application/pdf")}
        response = test_client.post(
            "/api/v1/extract",
            files=files,
            data={"api_key": TEST_API_KEY}
        )

    assert response.status_code == 200, f"Extraction failed: {response.status_code} - {response.text}"
    data = response.json()
    assert "request_id" in data, f"Unexpected response: {data}"
    print("✓ Document extraction test passed")
    return data["request_id"]

def test_get_status(test_client):
    """Test getting extraction status."""
    # Test with a non-existent ID to check the error handling
    test_id = "non-existent-id"
    response = test_client.get(f"/api/v1/status/{test_id}")
    
    # The API should return a 404 for non-existent IDs
    # or a 200 with a 'not found' status, depending on your implementation
    assert response.status_code in [200, 404], f"Unexpected status code: {response.status_code}"
    print("✓ Status check test passed")
    return response.json()

def test_get_result(test_client):
    """Test getting extraction result."""
    # Test with a non-existent ID to check the error handling
    test_id = "non-existent-id"
    response = test_client.get(f"/api/v1/result/{test_id}?include_pages=true")
    
    # The API should return a 404 for non-existent IDs
    # or a 200 with a 'not found' status, depending on your implementation
    assert response.status_code in [200, 404], f"Unexpected status code: {response.status_code}"
    print("✓ Result check test passed")
    return response.json()
