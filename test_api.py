import pytest
import asyncio
from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

from ted.main import app
from ted.database.base import Base
from ted.database.session import get_db

# Test configuration
TEST_API_KEY = "test_key_1234567890abcdef"
TEST_FILE = "test.pdf"

# Create test client
@pytest.fixture(scope="function")
def test_client():
    """Create a test client with overridden dependencies."""
    # Override the database dependency
    async def override_get_db():
        try:
            db = AsyncSessionLocal()
            yield db
        finally:
            await db.close()
    
    app.dependency_overrides[get_db] = override_get_db
    
    with TestClient(app) as client:
        yield client
    
    # Clear overrides after test
    app.dependency_overrides.clear()

# Setup test database
TEST_DATABASE_URL = "postgresql+asyncpg://postgres:postgres@localhost:5432/fps_dev_ted"
test_engine = create_async_engine(TEST_DATABASE_URL)
AsyncSessionLocal = sessionmaker(
    test_engine, class_=AsyncSession, expire_on_commit=False
)

@pytest.fixture(scope="session", autouse=True)
async def setup_test_db():
    """Set up test database before tests run."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    yield
    
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    
    await test_engine.dispose()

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
    
    # Clean up the test file
    if test_file.exists():
        test_file.unlink()
    
    return data["request_id"]

def test_get_status(test_client):
    """Test getting extraction status."""
    # Test with a non-existent but properly formatted UUID
    test_id = "00000000-0000-0000-0000-000000000000"
    response = test_client.get(f"/api/v1/status/{test_id}")
    
    # The API should return a 404 for non-existent IDs
    assert response.status_code == 404, f"Expected 404 for non-existent ID, got {response.status_code}"
    print("✓ Status check test passed")

def test_get_result(test_client):
    """Test getting extraction result."""
    # Test with a non-existent but properly formatted UUID
    test_id = "00000000-0000-0000-0000-000000000000"
    response = test_client.get(f"/api/v1/result/{test_id}?include_pages=true")
    
    # The API should return a 404 for non-existent IDs
    assert response.status_code == 404, f"Expected 404 for non-existent ID, got {response.status_code}"
    print("✓ Result check test passed")

if __name__ == "__main__":
    import sys
    import pytest
    
    # Run the tests with verbose output and print statements
    sys.exit(pytest.main([
        __file__,
        "-v",
        "-s",
        "--asyncio-mode=auto",
        "--log-cli-level=INFO"
    ]))