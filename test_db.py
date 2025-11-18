"""Test database connection and schema."""

import asyncio
import os
import sys

# Add the project root to the Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), 'src')))

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from ted.config import settings

async def test_db_connection():
    """Test database connection and schema."""
    print("Testing database connection...")
    
    # Create a direct connection to the database
    db_url = settings.async_database_url
    print(f"Connecting to database: {db_url}")
    
    try:
        engine = create_async_engine(db_url)
        
        async with engine.connect() as conn:
            # Test connection
            result = await conn.execute(text("SELECT 1"))
            print("✓ Database connection successful")
            
            # Check if schema exists
            result = await conn.execute(
                text("SELECT schema_name FROM information_schema.schemata WHERE schema_name = 'ted'")
            )
            schema_exists = result.scalar() is not None
            print(f"✓ Schema 'ted' exists: {schema_exists}")
            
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
            
            print("\nDatabase test completed successfully!")
            
    except Exception as e:
        print(f"Error: {e}")
        return False
    finally:
        if 'engine' in locals():
            await engine.dispose()
    
    return True

if __name__ == "__main__":
    asyncio.run(test_db_connection())
