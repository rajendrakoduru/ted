"""API request/response schemas."""

import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class ExtractionRequest(BaseModel):
    """Request schema for document extraction."""

    user_id: Optional[str] = Field(default=None, description="User ID for tracking")
    filename: Optional[str] = Field(default=None, description="Original filename")
    enable_llm_enrichment: bool = Field(default=True, description="Enable LLM enrichment")
    extract_tables: bool = Field(default=True, description="Extract tables")
    extract_forms: bool = Field(default=True, description="Extract forms")


class ExtractionResponse(BaseModel):
    """Response schema for extraction request."""

    request_id: str = Field(..., description="Unique request ID")
    correlation_id: str = Field(..., description="Correlation ID for tracking")
    status: str = Field(..., description="Request status")
    message: str = Field(..., description="Status message")


class ExtractionStatus(BaseModel):
    """Status schema for extraction request."""

    request_id: str
    correlation_id: str
    status: str
    filename: str
    total_pages: Optional[int] = None
    pages_processed: int = 0
    processing_time_seconds: Optional[float] = None
    total_cost_usd: Optional[float] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None


class ExtractionResult(BaseModel):
    """Result schema for completed extraction."""

    request_id: str
    correlation_id: str
    status: str
    filename: str
    total_pages: int
    extracted_text: str
    metadata: Optional[dict[str, Any]] = None
    pages: list[dict[str, Any]] = Field(default_factory=list)
    processing_time_seconds: float
    total_cost_usd: float
    created_at: datetime
    completed_at: Optional[datetime] = None


class CostSummary(BaseModel):
    """Cost summary for a user."""

    user_id: str
    total_requests: int
    total_cost_usd: float
    textract_cost_usd: float
    llm_cost_usd: float
    total_pages: int
    date_range: dict[str, Any]


class HealthResponse(BaseModel):
    """Health check response."""

    status: str
    version: str
    timestamp: datetime
    services: dict[str, str]

