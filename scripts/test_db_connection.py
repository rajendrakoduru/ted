"""Test database connection using settings from .env"""
import asyncio
import os
import sys
from dotenv import load_dotenv
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession

# Fix Windows console encoding
if sys.platform == "win32":
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')
    sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer, 'strict')

# Load environment variables from .env file
load_dotenv()

# Get database connection details from environment variables
DB_URL = f"postgresql+asyncpg://{os.getenv('TED_DB_USER')}:{os.getenv('TED_DB_PASSWORD')}@{os.getenv('TED_DB_HOST')}:{os.getenv('TED_DB_PORT')}/{os.getenv('TED_DB_NAME')}"

async def test_connection():
    """Test the database connection."""
    try:
        # Create async engine
        engine = create_async_engine(DB_URL, echo=True)
        
        # Create a session to test the connection
        async with engine.begin() as conn:
            # Execute a simple query to verify connection
            result = await conn.execute(text("SELECT 1"))
            await conn.commit()
            print("[SUCCESS] Connected to the database!")
            
            # Get database version
            version = await conn.scalar(text("SELECT version()"))
            print(f"Database version: {version}")
            
            # Check if the TED schema exists
            schema_exists = await conn.scalar(
                text("SELECT EXISTS(SELECT 1 FROM information_schema.schemata WHERE schema_name = 'ted')")
            )
            if schema_exists:
                print("\u2705 TED schema exists")
                # List tables in the TED schema
                print("\nTables in TED schema:")
                tables = await conn.execute(
                    text("""
                    SELECT table_name 
                    FROM information_schema.tables 
                    WHERE table_schema = 'ted'
                    """)
                )
                for table in tables:
                    print(f"- {table[0]}")
            else:
                print("❌ TED schema does not exist")
                
    except Exception as e:
        print(f"[ERROR] Failed to connect to the database: {e}")
    finally:
        if 'engine' in locals():
            await engine.dispose()

if __name__ == "__main__":
    print(f"Testing connection to {os.getenv('TED_DB_HOST')}:{os.getenv('TED_DB_PORT')}/{os.getenv('TED_DB_NAME')}...")
    try:
        asyncio.run(test_connection())
    except Exception as e:
        print(f"[ERROR] {e}")
