"""Database module for TED."""

from ted.database.base import Base
from ted.database.session import get_db, init_db

__all__ = ["Base", "get_db", "init_db"]

