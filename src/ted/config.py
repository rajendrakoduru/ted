"""Configuration management for TED."""

from enum import Enum
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class EnvironmentType(str, Enum):
    """Environment type enumeration."""

    LOCAL = "local"
    DEV = "dev"
    PROD = "prod"


class TextractMode(str, Enum):
    """Textract processing mode."""

    DETECT_TEXT = "detect_document_text"
    ANALYZE_DOCUMENT = "analyze_document"


class Settings(BaseSettings):
    """Application settings."""

    model_config = SettingsConfigDict(
        env_prefix="TED_",
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Environment
    env_type: EnvironmentType = Field(default=EnvironmentType.LOCAL)

    # Server
    host: str = Field(default="0.0.0.0")
    port: int = Field(default=8001)
    reload: bool = Field(default=False)

    # AWS Configuration
    aws_region: str = Field(default="us-east-1")
    aws_access_key_id: Optional[str] = Field(default=None)
    aws_secret_access_key: Optional[str] = Field(default=None)
    aws_session_token: Optional[str] = Field(default=None)

    # Amazon Textract
    textract_mode: TextractMode = Field(default=TextractMode.ANALYZE_DOCUMENT)
    textract_role_arn: Optional[str] = Field(default=None)
    textract_s3_bucket: str = Field(default="ted-temp-docs")
    textract_timeout: int = Field(default=300)  # seconds

    # Databricks LLM
    databricks_llm_endpoint: str = Field(...)
    databricks_llm_key: str = Field(...)
    databricks_llm_timeout: int = Field(default=60)  # seconds
    databricks_llm_max_retries: int = Field(default=3)

    # Database
    db_host: str = Field(default="localhost")
    db_port: int = Field(default=5432)
    db_name: str = Field(default="ted")
    db_user: str = Field(default="ted")
    db_password: str = Field(...)

    # Processing
    max_concurrent_pages: int = Field(default=5)
    temp_storage_path: str = Field(default="/tmp/ted")
    cleanup_temp_files: bool = Field(default=True)

    # Cost tracking (USD)
    textract_cost_per_page: float = Field(default=0.0015)  # Analyze Document
    databricks_llm_cost_per_1k_tokens: float = Field(default=0.008)

    # Observability
    log_level: str = Field(default="INFO")
    enable_metrics: bool = Field(default=True)
    metrics_port: int = Field(default=9090)

    # Security
    api_key_header: str = Field(default="X-API-Key")
    enable_auth: bool = Field(default=False)

    @property
    def database_url(self) -> str:
        """Construct database URL."""
        return f"postgresql://{self.db_user}:{self.db_password}@{self.db_host}:{self.db_port}/{self.db_name}"

    @property
    def async_database_url(self) -> str:
        """Construct async database URL."""
        return f"postgresql+asyncpg://{self.db_user}:{self.db_password}@{self.db_host}:{self.db_port}/{self.db_name}"


# Global settings instance
settings = Settings()

