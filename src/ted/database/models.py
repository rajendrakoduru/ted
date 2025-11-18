"""Database models for TED."""

import uuid
from datetime import datetime
from enum import Enum
from typing import Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ted.database.base import Base


class RequestStatus(str, Enum):
    """Extraction request status."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class User(Base):
    """User model."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    username: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), unique=True, nullable=True)
    api_key: Mapped[Optional[str]] = mapped_column(String(255), unique=True, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    rate_limit_per_hour: Mapped[int] = mapped_column(Integer, default=100)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    extraction_requests = relationship("ExtractionRequest", back_populates="user")
    cost_records = relationship("CostRecord", back_populates="user")


class ExtractionRequest(Base):
    """Extraction request model."""

    __tablename__ = "extraction_requests"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ted.users.id"), nullable=False, index=True
    )
    correlation_id: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(50), default=RequestStatus.PENDING.value)

    # Document info
    filename: Mapped[str] = mapped_column(String(500), nullable=False)
    file_type: Mapped[str] = mapped_column(String(50), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)  # bytes
    total_pages: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Processing info
    temp_file_path: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    s3_bucket: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    s3_key: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)

    # Results
    extracted_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    request_metadata: Mapped[Optional[dict]] = mapped_column("metadata", JSON, nullable=True)

    # Metrics
    processing_time_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_cost_usd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Relationships
    user = relationship("User", back_populates="extraction_requests")
    pages = relationship("PageData", back_populates="request", cascade="all, delete-orphan")
    cost_records = relationship(
        "CostRecord", back_populates="request", cascade="all, delete-orphan"
    )
    metrics = relationship("Metric", back_populates="request", cascade="all, delete-orphan")


class PageData(Base):
    """Page extraction data model."""

    __tablename__ = "page_data"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ted.extraction_requests.id"), nullable=False, index=True
    )
    page_number: Mapped[int] = mapped_column(Integer, nullable=False)

    # OCR Results
    raw_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    textract_response: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    ocr_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # LLM Results
    enriched_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    llm_response: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # Metadata
    bounding_boxes: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    tables: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    forms: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # Processing metrics
    ocr_time_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    llm_time_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # Relationships
    request = relationship("ExtractionRequest", back_populates="pages")


class CostRecord(Base):
    """Cost tracking model."""

    __tablename__ = "cost_records"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ted.users.id"), nullable=False, index=True
    )
    request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ted.extraction_requests.id"), nullable=False, index=True
    )

    # Cost breakdown
    service_type: Mapped[str] = mapped_column(
        String(50), nullable=False
    )  # 'textract' or 'databricks_llm'
    operation: Mapped[str] = mapped_column(String(100), nullable=False)
    units: Mapped[float] = mapped_column(Float, nullable=False)  # pages or tokens
    cost_usd: Mapped[float] = mapped_column(Float, nullable=False)

    # Metadata
    cost_metadata: Mapped[Optional[dict]] = mapped_column("metadata", JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # Relationships
    user = relationship("User", back_populates="cost_records")
    request = relationship("ExtractionRequest", back_populates="cost_records")


class Metric(Base):
    """Metrics and observability model."""

    __tablename__ = "metrics"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ted.extraction_requests.id"), nullable=False, index=True
    )

    # Metric data
    metric_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    metric_value: Mapped[float] = mapped_column(Float, nullable=False)
    metric_unit: Mapped[str] = mapped_column(String(50), nullable=False)

    # Tags/Labels
    tags: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # Relationships
    request = relationship("ExtractionRequest", back_populates="metrics")

