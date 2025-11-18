"""Metrics and observability utilities."""

import time
from contextlib import contextmanager
from typing import Any, Generator

from prometheus_client import Counter, Gauge, Histogram, start_http_server

from ted.config import settings
from ted.utils.logging import get_logger

logger = get_logger(__name__)

# Define Prometheus metrics
REQUESTS_TOTAL = Counter(
    "ted_requests_total", "Total extraction requests", ["status", "user_id"]
)

REQUESTS_IN_PROGRESS = Gauge(
    "ted_requests_in_progress", "Requests currently being processed"
)

PAGES_PROCESSED = Counter("ted_pages_processed_total", "Total pages processed", ["service"])

OCR_LATENCY = Histogram(
    "ted_ocr_latency_seconds", "OCR processing latency", buckets=[0.1, 0.5, 1, 2, 5, 10, 30]
)

LLM_LATENCY = Histogram(
    "ted_llm_latency_seconds", "LLM processing latency", buckets=[0.1, 0.5, 1, 2, 5, 10, 30]
)

COST_TOTAL = Counter("ted_cost_usd_total", "Total cost in USD", ["service", "user_id"])

ERRORS_TOTAL = Counter("ted_errors_total", "Total errors", ["error_type", "service"])


@contextmanager
def track_time(metric: Histogram) -> Generator[dict[str, Any], None, None]:
    """Context manager to track execution time."""
    start_time = time.time()
    result = {"duration": 0.0}

    try:
        yield result
    finally:
        duration = time.time() - start_time
        result["duration"] = duration
        metric.observe(duration)


def start_metrics_server() -> None:
    """Start Prometheus metrics server."""
    if settings.enable_metrics:
        try:
            start_http_server(settings.metrics_port)
            logger.info(f"Metrics server started on port {settings.metrics_port}")
        except Exception as e:
            logger.error(f"Failed to start metrics server: {e}")


def record_request(status: str, user_id: str) -> None:
    """Record request metrics."""
    REQUESTS_TOTAL.labels(status=status, user_id=user_id).inc()


def record_page_processed(service: str) -> None:
    """Record page processing."""
    PAGES_PROCESSED.labels(service=service).inc()


def record_cost(service: str, user_id: str, cost: float) -> None:
    """Record cost metrics."""
    COST_TOTAL.labels(service=service, user_id=user_id).inc(cost)


def record_error(error_type: str, service: str) -> None:
    """Record error metrics."""
    ERRORS_TOTAL.labels(error_type=error_type, service=service).inc()

