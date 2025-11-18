"""Database session management."""

from typing import AsyncGenerator

from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session, sessionmaker

from ted.config import settings
from ted.database.base import Base

def get_database_url() -> str:
    """Get the database URL with the correct schema settings."""
    db_url = settings.database_url
    if 'postgresql://' in db_url:
        if '?' in db_url:
            return db_url.replace('postgresql://', 'postgresql+psycopg2://')
        return f"{db_url}?options=-c%20search_path=ted,public"
    return db_url

def get_async_database_url() -> str:
    """Get the async database URL with the correct schema settings."""
    db_url = settings.async_database_url
    if 'postgresql://' in db_url:
        db_url = db_url.replace('postgresql://', 'postgresql+asyncpg://')
        if '?' not in db_url:
            db_url += '?server_settings=search_path=ted,public'
    return db_url

# Sync engine
engine = create_engine(
    get_database_url(),
    echo=settings.env_type == "local",
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)

# Async engine
async_engine = create_async_engine(
    get_async_database_url(),
    echo=settings.env_type == "local",
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)

# Session makers
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
AsyncSessionLocal = async_sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=async_engine,
    class_=AsyncSession,
)


def init_db() -> None:
    """Initialize database tables."""
    Base.metadata.create_all(bind=engine)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Get async database session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()

