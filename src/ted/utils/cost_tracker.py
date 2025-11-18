"""Cost tracking utilities."""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from ted.database.models import CostRecord
from ted.utils.logging import get_logger
from ted.utils.metrics import record_cost

logger = get_logger(__name__)


class CostTracker:
    """Track costs for Textract and LLM operations."""

    def __init__(self, db_session: AsyncSession, user_id: uuid.UUID, request_id: uuid.UUID):
        """Initialize cost tracker."""
        self.db_session = db_session
        self.user_id = user_id
        self.request_id = request_id
        self.total_cost = 0.0

    async def record_textract_cost(
        self,
        pages: int,
        cost_per_page: float,
        operation: str = "analyze_document",
        metadata: Optional[dict] = None,
    ) -> float:
        """Record Textract OCR cost."""
        cost = pages * cost_per_page

        cost_record = CostRecord(
            user_id=self.user_id,
            request_id=self.request_id,
            service_type="textract",
            operation=operation,
            units=float(pages),
            cost_usd=cost,
            metadata=metadata or {},
        )

        self.db_session.add(cost_record)
        self.total_cost += cost

        # Record metrics
        record_cost("textract", str(self.user_id), cost)

        logger.info(
            f"Textract cost recorded: {pages} pages × ${cost_per_page} = ${cost:.4f}",
            extra={"service": "textract", "pages": pages, "cost": cost},
        )

        return cost

    async def record_llm_cost(
        self,
        tokens: int,
        cost_per_1k_tokens: float,
        operation: str = "text_enrichment",
        metadata: Optional[dict] = None,
    ) -> float:
        """Record LLM processing cost."""
        cost = (tokens / 1000.0) * cost_per_1k_tokens

        cost_record = CostRecord(
            user_id=self.user_id,
            request_id=self.request_id,
            service_type="databricks_llm",
            operation=operation,
            units=float(tokens),
            cost_usd=cost,
            metadata=metadata or {},
        )

        self.db_session.add(cost_record)
        self.total_cost += cost

        # Record metrics
        record_cost("databricks_llm", str(self.user_id), cost)

        logger.info(
            f"LLM cost recorded: {tokens} tokens × ${cost_per_1k_tokens}/1k = ${cost:.4f}",
            extra={"service": "databricks_llm", "tokens": tokens, "cost": cost},
        )

        return cost

    async def get_total_cost(self) -> float:
        """Get total accumulated cost."""
        return self.total_cost

