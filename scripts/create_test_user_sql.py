"""Script to create a test user using raw SQL."""

import asyncio
import uuid
from sqlalchemy import text
from ted.database.session import AsyncSessionLocal

async def create_test_user_sql(username: str = "test_user"):
    """Create a test user using raw SQL."""
    async with AsyncSessionLocal() as session:
        # Check if user exists
        result = await session.execute(
            text("SELECT id FROM ted.users WHERE username = :username"),
            {"username": username}
        )
        
        if result.scalar():
            print(f"User '{username}' already exists")
            return
            
        # Create new user
        user_id = str(uuid.uuid4())
        api_key = f"test_key_{uuid.uuid4().hex[:16]}"
        email = f"{username}@example.com"
        
        await session.execute(
            text("""
            INSERT INTO ted.users 
            (id, username, email, api_key, is_active, rate_limit_per_hour, created_at, updated_at)
            VALUES 
            (:id, :username, :email, :api_key, true, 100, NOW(), NOW())
            """),
            {
                "id": user_id,
                "username": username,
                "email": email,
                "api_key": api_key
            }
        )
        await session.commit()
        
        print(f"Created test user:")
        print(f"  ID: {user_id}")
        print(f"  Username: {username}")
        print(f"  Email: {email}")
        print(f"  API Key: {api_key}")
        
        return user_id

if __name__ == "__main__":
    import sys
    username = sys.argv[1] if len(sys.argv) > 1 else "test_user"
    asyncio.run(create_test_user_sql(username))
