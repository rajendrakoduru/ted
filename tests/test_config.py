"""Tests for configuration module."""

import pytest
from ted.config import Settings, EnvironmentType, TextractMode


def test_settings_defaults():
    """Test default settings values."""
    settings = Settings(
        databricks_llm_endpoint="https://test.databricks.com",
        databricks_llm_key="test-key",
        db_password="test-password",
    )

    assert settings.env_type == EnvironmentType.LOCAL
    assert settings.host == "0.0.0.0"
    assert settings.port == 8001
    assert settings.aws_region == "us-east-1"
    assert settings.textract_mode == TextractMode.ANALYZE_DOCUMENT


def test_database_url():
    """Test database URL construction."""
    settings = Settings(
        databricks_llm_endpoint="https://test.databricks.com",
        databricks_llm_key="test-key",
        db_host="localhost",
        db_port=5432,
        db_name="test_db",
        db_user="test_user",
        db_password="test_pass",
    )

    expected = "postgresql://test_user:test_pass@localhost:5432/test_db"
    assert settings.database_url == expected


def test_async_database_url():
    """Test async database URL construction."""
    settings = Settings(
        databricks_llm_endpoint="https://test.databricks.com",
        databricks_llm_key="test-key",
        db_host="localhost",
        db_port=5432,
        db_name="test_db",
        db_user="test_user",
        db_password="test_pass",
    )

    expected = "postgresql+asyncpg://test_user:test_pass@localhost:5432/test_db"
    assert settings.async_database_url == expected

