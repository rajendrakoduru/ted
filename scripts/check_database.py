"""Script to check database schema and tables."""

import asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from ted.config import settings

async def check_database():
    """Check database schema and tables."""
    # Create a direct connection to the database
    db_url = settings.async_database_url.replace('+asyncpg', '')
    engine = create_async_engine(db_url)
    
    async with engine.connect() as conn:
        # Check if schema exists
        result = await conn.execute(
            text("SELECT schema_name FROM information_schema.schemata WHERE schema_name = 'ted'")
        )
        schema_exists = result.scalar() is not None
        print(f"Schema 'ted' exists: {schema_exists}")
        
        if schema_exists:
            # List all tables in the 'ted' schema
            result = await conn.execute(
                text("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'ted'
                ORDER BY table_name
                """)
            )
            tables = [row[0] for row in result]
            print("\nTables in 'ted' schema:")
            for table in tables:
                print(f"- {table}")
    
    await engine.dispose()

if __name__ == "__main__":
    asyncio.run(check_database())
