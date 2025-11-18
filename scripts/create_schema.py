"""Script to create the 'ted' schema if it doesn't exist."""

import asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from ted.config import settings

async def create_schema():
    """Create the 'ted' schema if it doesn't exist."""
    # Create an engine without specifying the schema in the URL
    db_url = settings.async_database_url.rsplit('/', 1)[0] + '/postgres'
    engine = create_async_engine(
        db_url,
        echo=True,
        pool_pre_ping=True,
    )
    
    async with engine.connect() as conn:
        # Create the schema if it doesn't exist
        await conn.execute(text("CREATE SCHEMA IF NOT EXISTS ted"))
        await conn.commit()
        print("Schema 'ted' has been created or already exists.")
    
    await engine.dispose()

if __name__ == "__main__":
    asyncio.run(create_schema())
