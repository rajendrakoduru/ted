import asyncio
import uuid
from datetime import datetime, timezone
from ted.workflows.extraction_graph import ExtractionWorkflow
from ted.services.textract_service import TextractService
from ted.services.databricks_llm_service import DatabricksLLMService
from ted.database.session import get_db, init_db, AsyncSessionLocal
from ted.database.models import User, ExtractionRequest, RequestStatus

async def main():
    print("Starting extraction test with real database...")
    
    # Initialize database
    init_db()
    
    # Get a database session
    db = AsyncSessionLocal()
    
    try:
        # Try to get the test user by username instead of ID
        from sqlalchemy import select
        
        result = await db.execute(select(User).where(User.username == 'test_user'))
        test_user = result.scalar_one_or_none()
        
        if not test_user:
            # If user doesn't exist, create one with a new UUID
            test_user = User(
                username='test_user',
                email='test@example.com',
                is_active=True,
                created_at=datetime.utcnow().replace(tzinfo=None),
                updated_at=datetime.utcnow().replace(tzinfo=None)
            )
            db.add(test_user)
            await db.commit()
            await db.refresh(test_user)
            print("Created new test user")
        else:
            print(f"Using existing test user: {test_user.id}")
            
        # Initialize services
        textract = TextractService()
        llm = DatabricksLLMService()
        workflow = ExtractionWorkflow(textract, llm)
        
        # Set up test file and parameters
        import os
        file_path = os.path.join("sample_data", "cms_test.png")
        
        # Verify file exists
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Test file not found: {os.path.abspath(file_path)}")
            
        file_type = "png"  # Set file type for PNG
        
        # Get the user ID before any potential session issues
        user_id = str(test_user.id)
        
        # Create a new extraction request in the database
        request_id = str(uuid.uuid4())
        correlation_id = f"test-run-{uuid.uuid4()}"
        
        # Create the extraction request with all required fields
        extraction_request = ExtractionRequest(
            id=uuid.UUID(request_id),
            user_id=uuid.UUID(user_id),  # Convert to UUID object
            correlation_id=correlation_id,
            status=RequestStatus.PENDING.value,
            filename="cms_test.png",
            file_type=file_type,
            file_size=os.path.getsize(file_path),
            created_at=datetime.utcnow().replace(tzinfo=None),
            request_metadata={},
        )
        
        try:
            db.add(extraction_request)
            await db.commit()
            await db.refresh(extraction_request)
            
            # Now run the workflow with the created request
            result = await workflow.run(
                request_id=request_id,
                user_id=user_id,  # Use the pre-fetched user_id
                correlation_id=correlation_id,
                file_path=file_path,
                filename="cms_test.png",
                file_type=file_type,
                db_session=db
            )
        except Exception as e:
            await db.rollback()
            raise
        
        # Show results
        print("\n=== Extraction Results ===")
        print(f"Status: {result.get('status', 'unknown')}")
        if 'total_pages' in result:
            print(f"Pages: {result['total_pages']}")
        if 'extracted_text' in result:
            print(f"Extracted text: {result['extracted_text'][:200]}...")
        if result.get('errors'):
            print(f"\nErrors: {result['errors']}")
            
    except Exception as e:
        print(f"\nError during extraction: {str(e)}")
        import traceback
        traceback.print_exc()
    finally:
        await db.close()

if __name__ == "__main__":
    asyncio.run(main())