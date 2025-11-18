"""Script to check the users table structure and contents."""

import asyncio
from sqlalchemy import text
from ted.database.session import AsyncSessionLocal

async def check_users_table():
    """Check the users table structure and contents."""
    async with AsyncSessionLocal() as session:
        # Check table structure
        print("\n=== Table Structure ===")
        result = await session.execute(
            text("""
            SELECT column_name, data_type, is_nullable
            FROM information_schema.columns
            WHERE table_schema = 'ted' AND table_name = 'users'
            ORDER BY ordinal_position
            """)
        
        print("\nUsers table columns:")
        for row in result:
            print(f"- {row.column_name}: {row.data_type} (Nullable: {row.is_nullable})")
        
        # Check existing users
        print("\n=== Existing Users ===")
        users = await session.execute(
            text("SELECT id, username, email, is_active FROM ted.users")
        )
        
        if users.rowcount == 0:
            print("No users found in the database.")
        else:
            print(f"Found {users.rowcount} users:")
            for user in users:
                print(f"- ID: {user.id}, Username: {user.username}, Email: {user.email}, Active: {user.is_active}")

if __name__ == "__main__":
    asyncio.run(check_users_table())
