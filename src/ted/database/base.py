"""Database base classes."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class for all database models."""
    __table_args__ = {'schema': 'ted'}

