"""Script to create a test user in the database."""

import asyncio
import uuid

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from ted.database.models import User
from ted.database.session import AsyncSessionLocal


async def create_test_user(username: str = "test_user") -> str:
    """Create a test user."""
    async with AsyncSessionLocal() as session:
        # Check if user exists using SQLAlchemy Core
        stmt = text("SELECT * FROM users WHERE username = :username").bindparams(username=username)
        result = await session.execute(stmt)
        user = result.first()

        if user:
            print(f"User '{username}' already exists")
            return str(user[0])

        # Create new user
        new_user = User(
            username=username,
            email=f"{username}@example.com",
            api_key=f"test_key_{uuid.uuid4().hex[:16]}",
            is_active=True,
            rate_limit_per_hour=100,
        )

        session.add(new_user)
        await session.commit()
        await session.refresh(new_user)

        print(f"Created test user:")
        print(f"  ID: {new_user.id}")
        print(f"  Username: {new_user.username}")
        print(f"  API Key: {new_user.api_key}")
        print(f"  Email: {new_user.email}")

        return str(new_user.id)


if __name__ == "__main__":
    user_id = asyncio.run(create_test_user())
    print(f"\nTest user created with ID: {user_id}")

