"""Python SDK client for TED."""

import asyncio
import time
from pathlib import Path
from typing import Any, Optional

import httpx

from ted.utils.logging import get_logger

logger = get_logger(__name__)


class TEDClient:
    """Python client for TED API."""

    def __init__(self, base_url: str = "http://localhost:8001", api_key: Optional[str] = None):
        """
        Initialize TED client.

        Args:
            base_url: Base URL of TED server
            api_key: Optional API key for authentication
        """
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.client = httpx.AsyncClient(timeout=300.0)

    def _get_headers(self) -> dict[str, str]:
        """Get request headers."""
        headers = {}
        if self.api_key:
            headers["X-API-Key"] = self.api_key
        return headers

    async def extract_document(
        self,
        file_path: str,
        user_id: Optional[str] = None,
        enable_llm_enrichment: bool = True,
        wait_for_completion: bool = False,
        poll_interval: float = 2.0,
    ) -> dict[str, Any]:
        """
        Extract text from a document.

        Args:
            file_path: Path to document file
            user_id: Optional user ID for tracking
            enable_llm_enrichment: Enable LLM enrichment (default: True)
            wait_for_completion: Wait for extraction to complete (default: False)
            poll_interval: Polling interval in seconds when waiting (default: 2.0)

        Returns:
            Extraction response or result if wait_for_completion=True
        """
        file_path_obj = Path(file_path)
        if not file_path_obj.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        # Prepare form data
        files = {"file": (file_path_obj.name, open(file_path, "rb"))}
        data = {
            "enable_llm_enrichment": str(enable_llm_enrichment).lower(),
        }
        if user_id:
            data["user_id"] = user_id

        # Submit extraction request
        response = await self.client.post(
            f"{self.base_url}/api/v1/extract",
            headers=self._get_headers(),
            files=files,
            data=data,
        )
        response.raise_for_status()
        result = response.json()

        logger.info(
            f"Extraction request submitted: {result['request_id']}",
            extra={"request_id": result["request_id"], "filename": file_path_obj.name},
        )

        # Wait for completion if requested
        if wait_for_completion:
            request_id = result["request_id"]
            return await self.wait_for_completion(request_id, poll_interval)

        return result

    async def get_status(self, request_id: str) -> dict[str, Any]:
        """
        Get status of extraction request.

        Args:
            request_id: Request ID

        Returns:
            Status information
        """
        response = await self.client.get(
            f"{self.base_url}/api/v1/status/{request_id}",
            headers=self._get_headers(),
        )
        response.raise_for_status()
        return response.json()

    async def get_result(
        self, request_id: str, include_pages: bool = False
    ) -> dict[str, Any]:
        """
        Get result of completed extraction.

        Args:
            request_id: Request ID
            include_pages: Include per-page details (default: False)

        Returns:
            Extraction result
        """
        response = await self.client.get(
            f"{self.base_url}/api/v1/result/{request_id}",
            headers=self._get_headers(),
            params={"include_pages": include_pages},
        )
        response.raise_for_status()
        return response.json()

    async def get_costs(self, user_id: str) -> dict[str, Any]:
        """
        Get cost summary for a user.

        Args:
            user_id: User ID

        Returns:
            Cost summary
        """
        response = await self.client.get(
            f"{self.base_url}/api/v1/costs/{user_id}",
            headers=self._get_headers(),
        )
        response.raise_for_status()
        return response.json()

    async def health_check(self) -> dict[str, Any]:
        """
        Check service health.

        Returns:
            Health status
        """
        response = await self.client.get(
            f"{self.base_url}/api/v1/health",
            headers=self._get_headers(),
        )
        response.raise_for_status()
        return response.json()

    async def wait_for_completion(
        self, request_id: str, poll_interval: float = 2.0, timeout: float = 600.0
    ) -> dict[str, Any]:
        """
        Wait for extraction to complete.

        Args:
            request_id: Request ID
            poll_interval: Polling interval in seconds (default: 2.0)
            timeout: Maximum wait time in seconds (default: 600.0)

        Returns:
            Extraction result

        Raises:
            TimeoutError: If extraction doesn't complete within timeout
        """
        start_time = time.time()

        while True:
            # Check status
            status = await self.get_status(request_id)

            if status["status"] == "completed":
                logger.info(f"Extraction completed: {request_id}")
                return await self.get_result(request_id)

            elif status["status"] == "failed":
                error_msg = status.get("error_message", "Unknown error")
                logger.error(f"Extraction failed: {error_msg}")
                raise RuntimeError(f"Extraction failed: {error_msg}")

            # Check timeout
            elapsed = time.time() - start_time
            if elapsed > timeout:
                raise TimeoutError(f"Extraction timed out after {timeout}s")

            # Log progress
            pages_processed = status.get("pages_processed", 0)
            total_pages = status.get("total_pages")
            if total_pages:
                logger.info(
                    f"Processing: {pages_processed}/{total_pages} pages",
                    extra={"request_id": request_id, "progress": f"{pages_processed}/{total_pages}"},
                )
            else:
                logger.info(f"Processing: {status['status']}", extra={"request_id": request_id})

            # Wait before next poll
            await asyncio.sleep(poll_interval)

    async def close(self):
        """Close the client."""
        await self.client.aclose()

    async def __aenter__(self):
        """Async context manager entry."""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.close()


# Synchronous wrapper functions
class TEDClientSync:
    """Synchronous wrapper for TEDClient."""

    def __init__(self, base_url: str = "http://localhost:8001", api_key: Optional[str] = None):
        """Initialize synchronous client."""
        self.client = TEDClient(base_url, api_key)

    def extract_document(
        self,
        file_path: str,
        user_id: Optional[str] = None,
        enable_llm_enrichment: bool = True,
        wait_for_completion: bool = False,
        poll_interval: float = 2.0,
    ) -> dict[str, Any]:
        """Extract text from document (synchronous)."""
        return asyncio.run(
            self.client.extract_document(
                file_path, user_id, enable_llm_enrichment, wait_for_completion, poll_interval
            )
        )

    def get_status(self, request_id: str) -> dict[str, Any]:
        """Get status (synchronous)."""
        return asyncio.run(self.client.get_status(request_id))

    def get_result(self, request_id: str, include_pages: bool = False) -> dict[str, Any]:
        """Get result (synchronous)."""
        return asyncio.run(self.client.get_result(request_id, include_pages))

    def get_costs(self, user_id: str) -> dict[str, Any]:
        """Get costs (synchronous)."""
        return asyncio.run(self.client.get_costs(user_id))

    def health_check(self) -> dict[str, Any]:
        """Health check (synchronous)."""
        return asyncio.run(self.client.health_check())

    def close(self):
        """Close the client."""
        asyncio.run(self.client.close())

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()

