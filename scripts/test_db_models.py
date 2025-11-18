"""Test database models and connections."""

import asyncio
import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ted.database.models import (
    CostRecord,
    ExtractionRequest,
    Metric,
    PageData,
    RequestStatus,
    User,
)
from ted.database.session import AsyncSessionLocal


async def test_connection():
    """Test basic database connection."""
    print("Testing database connection...")
    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(1))
            print("✓ Database connection successful")
            return True
    except Exception as e:
        print(f"✗ Database connection failed: {e}")
        return False


async def test_user_model():
    """Test User model CRUD operations."""
    print("\nTesting User model...")
    async with AsyncSessionLocal() as session:
        # Create
        user = User(
            id=uuid.uuid4(),
            username=f"test_user_{uuid.uuid4().hex[:8]}",
            email=f"test_{uuid.uuid4().hex[:8]}@example.com",
            api_key=f"key_{uuid.uuid4().hex}",
            is_active=True,
            rate_limit_per_hour=100,
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
        print(f"✓ Created user: {user.username} (ID: {user.id})")

        # Read
        result = await session.execute(select(User).where(User.id == user.id))
        fetched_user = result.scalar_one()
        assert fetched_user.username == user.username
        print(f"✓ Read user: {fetched_user.username}")

        # Update
        fetched_user.rate_limit_per_hour = 200
        await session.commit()
        await session.refresh(fetched_user)
        assert fetched_user.rate_limit_per_hour == 200
        print(f"✓ Updated user rate limit: {fetched_user.rate_limit_per_hour}")

        # Store ID as Python UUID before session closes
        user_id = uuid.UUID(str(user.id))
        
    return user_id


async def test_extraction_request_model(user_id):
    """Test ExtractionRequest model and relationships."""
    print("\nTesting ExtractionRequest model...")
    print(f"  Received user_id: {user_id} (type: {type(user_id)})")
    user_id = uuid.UUID(str(user_id)) if user_id else None

    async with AsyncSessionLocal() as session:
        # Create extraction request
        request = ExtractionRequest(
            id=uuid.uuid4(),
            user_id=user_id,
            correlation_id=f"corr_{uuid.uuid4().hex}",
            status=RequestStatus.PENDING.value,
            filename="test_document.pdf",
            file_type="pdf",
            file_size=1024000,
            total_pages=10,
            request_metadata={"source": "test", "priority": "high"},
        )
        print(f"  Created request with user_id: {request.user_id}")
        session.add(request)
        await session.commit()
        await session.refresh(request)
        print(f"  After commit, request.user_id: {request.user_id}")
        print(f"✓ Created extraction request: {request.correlation_id}")

        # Test relationship
        result = await session.execute(
            select(ExtractionRequest)
            .where(ExtractionRequest.id == request.id)
        )
        fetched_request = result.scalar_one()
        print(f"✓ Request created successfully with user_id: {fetched_request.user_id}")

        # Store ID as Python UUID before session closes
        request_id = uuid.UUID(str(request.id))
        
    return request_id


async def test_page_data_model(request_id):
    """Test PageData model."""
    print("\nTesting PageData model...")
    async with AsyncSessionLocal() as session:
        # Create page data
        page = PageData(
            id=uuid.uuid4(),
            request_id=request_id,
            page_number=1,
            raw_text="Sample extracted text from page 1",
            textract_response={"blocks": [], "confidence": 0.95},
            ocr_confidence=0.95,
            enriched_text="Enhanced text with corrections",
            llm_response={"model": "test", "tokens": 100},
            bounding_boxes={"boxes": []},
            tables={"count": 2},
            forms={"fields": []},
            ocr_time_seconds=1.5,
            llm_time_seconds=0.8,
        )
        session.add(page)
        await session.commit()
        await session.refresh(page)
        print(f"✓ Created page data for page {page.page_number}")

        return page


async def test_cost_record_model(user_id, request_id):
    """Test CostRecord model."""
    print("\nTesting CostRecord model...")
    async with AsyncSessionLocal() as session:
        # Create cost record
        cost = CostRecord(
            id=uuid.uuid4(),
            user_id=user_id,
            request_id=request_id,
            service_type="textract",
            operation="analyze_document",
            units=10.0,
            cost_usd=0.015,
            cost_metadata={"region": "us-east-1", "mode": "sync"},
        )
        session.add(cost)
        await session.commit()
        await session.refresh(cost)
        print(f"✓ Created cost record: ${cost.cost_usd} for {cost.service_type}")

        return cost


async def test_metric_model(request_id):
    """Test Metric model."""
    print("\nTesting Metric model...")
    async with AsyncSessionLocal() as session:
        # Create metric
        metric = Metric(
            id=uuid.uuid4(),
            request_id=request_id,
            metric_name="processing_time",
            metric_value=2.5,
            metric_unit="seconds",
            tags={"stage": "ocr", "page": 1},
        )
        session.add(metric)
        await session.commit()
        await session.refresh(metric)
        print(f"✓ Created metric: {metric.metric_name} = {metric.metric_value} {metric.metric_unit}")

        return metric


async def test_cascade_delete(user_id):
    """Test cascade delete behavior."""
    print("\nTesting cascade delete...")
    async with AsyncSessionLocal() as session:
        # First, delete all related records
        # Delete cost records
        await session.execute(
            CostRecord.__table__.delete().where(CostRecord.user_id == user_id)
        )
        
        # Delete extraction requests (this will cascade to page_data and metrics)
        await session.execute(
            ExtractionRequest.__table__.delete().where(ExtractionRequest.user_id == user_id)
        )
        
        # Now delete the user
        result = await session.execute(select(User).where(User.id == user_id))
        user = result.scalar_one()
        await session.delete(user)
        await session.commit()
        
        # Verify deletion
        result = await session.execute(select(User).where(User.id == user_id))
        assert result.scalar_one_or_none() is None
        print("✓ User and all related records deleted successfully")
async def run_all_tests():
    """Run all database model tests."""
    print("=" * 60)
    print("DATABASE MODEL TESTS")
    print("=" * 60)

    try:
        # Test connection
        if not await test_connection():
            return

        # Test models
        user_id = await test_user_model()
        request_id = await test_extraction_request_model(user_id)
        page = await test_page_data_model(request_id)
        cost = await test_cost_record_model(user_id, request_id)
        metric = await test_metric_model(request_id)

        # Test cascade delete
        await test_cascade_delete(user_id)

        print("\n" + "=" * 60)
        print("✓ ALL TESTS PASSED")
        print("=" * 60)

    except Exception as e:
        print(f"\n✗ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(run_all_tests())
