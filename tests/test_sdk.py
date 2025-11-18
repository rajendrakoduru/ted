"""Tests for Python SDK."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from ted.sdk import TEDClient


@pytest.mark.asyncio
async def test_client_initialization():
    """Test client initialization."""
    client = TEDClient(base_url="http://test.com", api_key="test-key")

    assert client.base_url == "http://test.com"
    assert client.api_key == "test-key"

    await client.close()


@pytest.mark.asyncio
async def test_health_check():
    """Test health check."""
    with patch("httpx.AsyncClient.get") as mock_get:
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "status": "healthy",
            "version": "1.0.0",
        }
        mock_response.raise_for_status = MagicMock()
        mock_get.return_value = mock_response

        client = TEDClient(base_url="http://test.com")

        result = await client.health_check()

        assert result["status"] == "healthy"
        assert result["version"] == "1.0.0"

        await client.close()


@pytest.mark.asyncio
async def test_get_headers():
    """Test header generation."""
    client_with_key = TEDClient(base_url="http://test.com", api_key="my-key")
    headers = client_with_key._get_headers()
    assert headers["X-API-Key"] == "my-key"

    client_without_key = TEDClient(base_url="http://test.com")
    headers = client_without_key._get_headers()
    assert "X-API-Key" not in headers

    await client_with_key.close()
    await client_without_key.close()

