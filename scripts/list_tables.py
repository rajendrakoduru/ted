"""Script to list all tables in the 'ted' schema."""

import asyncio
from sqlalchemy import text
from ted.database.session import async_engine

async def list_tables():
    """List all tables in the 'ted' schema."""
    async with async_engine.connect() as conn:
        # List tables in the 'ted' schema
        result = await conn.execute(
            text("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'ted'
            """)
        )
        tables = [row[0] for row in result]
        print("\nTables in 'ted' schema:")
        for table in tables:
            print(f"- {table}")

if __name__ == "__main__":
    asyncio.run(list_tables())
