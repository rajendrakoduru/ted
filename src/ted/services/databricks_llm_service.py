"""Databricks LLM service for text enrichment."""

import asyncio
from typing import Any, Optional

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from ted.config import settings
from ted.utils.logging import get_logger
from ted.utils.metrics import LLM_LATENCY, record_page_processed, track_time

logger = get_logger(__name__)


class DatabricksLLMService:
    """Service for Databricks LLM Model Serving."""

    def __init__(self):
        """Initialize Databricks LLM service."""
        # Normalize endpoint to avoid double '/invocations'
        ep = (settings.databricks_llm_endpoint or "").rstrip("/")
        self.endpoint_url = ep[:-12] if ep.lower().endswith("/invocations") else ep
        self.api_key = settings.databricks_llm_key
        self.timeout = settings.databricks_llm_timeout
        self.max_retries = settings.databricks_llm_max_retries

    def _get_headers(self) -> dict[str, str]:
        """Get request headers."""
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((httpx.HTTPError, httpx.TimeoutException)),
    )
    async def enrich_text(
        self,
        raw_text: str,
        page_number: int,
        context: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Enrich extracted text using LLM."""
        with track_time(LLM_LATENCY) as timing:
            try:
                # Build prompt for text enrichment
                prompt = self._build_enrichment_prompt(raw_text, context)

                # Call Databricks LLM endpoint
                async with httpx.AsyncClient() as client:
                    response = await client.post(
                        f"{self.endpoint_url}/invocations",
                        headers=self._get_headers(),
                        # Use chat-style payload expected by many Databricks endpoints
                        json={
                            "messages": [
                                {
                                    "role": "user",
                                    "content": prompt,
                                }
                            ],
                            "max_tokens": 2048,
                            "temperature": 0.1,  # Low temperature for consistent extraction
                            "top_p": 0.95,
                        },
                        timeout=self.timeout,
                    )

                    response.raise_for_status()
                    result = response.json()

                # Parse LLM response
                enriched_data = self._parse_llm_response(result, raw_text)
                enriched_data["processing_time"] = timing["duration"]
                enriched_data["page_number"] = page_number

                # Estimate token usage (rough approximation)
                estimated_tokens = self._estimate_tokens(prompt, result)
                enriched_data["estimated_tokens"] = estimated_tokens

                record_page_processed("databricks_llm")

                logger.info(
                    f"LLM enrichment completed for page {page_number} in {timing['duration']:.2f}s",
                    extra={
                        "page_number": page_number,
                        "tokens": estimated_tokens,
                        "duration": timing["duration"],
                    },
                )

                return enriched_data

            except httpx.HTTPError as e:
                logger.error(
                    f"Databricks LLM API error for page {page_number}: {e}",
                    extra={"page_number": page_number, "error": str(e)},
                )
                raise
            except Exception as e:
                logger.error(
                    f"Unexpected error in LLM enrichment for page {page_number}: {e}",
                    extra={"page_number": page_number, "error": str(e)},
                )
                raise

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((httpx.HTTPError, httpx.TimeoutException)),
    )
    async def clean_text(
        self,
        raw_text: str,
        page_number: int = 1,
        context: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Clean and normalize OCR text without entity extraction.
        
        This is a simpler alternative to enrich_text() that focuses only on:
        - Fixing OCR errors and typos
        - Normalizing whitespace and formatting
        - Returning clean, readable text
        """
        with track_time(LLM_LATENCY) as timing:
            try:
                # Build simple cleaning prompt
                prompt = self._build_cleaning_prompt(raw_text)

                # Call Databricks LLM endpoint
                async with httpx.AsyncClient() as client:
                    response = await client.post(
                        f"{self.endpoint_url}/invocations",
                        headers=self._get_headers(),
                        json={
                            "messages": [
                                {
                                    "role": "user",
                                    "content": prompt,
                                }
                            ],
                            "max_tokens": 4096,
                            "temperature": 0.1,
                            "top_p": 0.95,
                        },
                        timeout=self.timeout,
                    )

                    response.raise_for_status()
                    result = response.json()

                # Parse LLM response
                cleaned_data = self._parse_llm_response(result, raw_text)
                cleaned_data["processing_time"] = timing["duration"]
                cleaned_data["page_number"] = page_number

                # Estimate token usage
                estimated_tokens = self._estimate_tokens(prompt, result)
                cleaned_data["estimated_tokens"] = estimated_tokens

                record_page_processed("databricks_llm")

                logger.info(
                    f"Text cleaning completed for page {page_number} in {timing['duration']:.2f}s",
                    extra={
                        "page_number": page_number,
                        "tokens": estimated_tokens,
                        "duration": timing["duration"],
                    },
                )

                return cleaned_data

            except httpx.HTTPError as e:
                logger.error(
                    f"Databricks LLM API error for page {page_number}: {e}",
                    extra={"page_number": page_number, "error": str(e)},
                )
                raise
            except Exception as e:
                logger.error(
                    f"Unexpected error in text cleaning for page {page_number}: {e}",
                    extra={"page_number": page_number, "error": str(e)},
                )
                raise

    async def classify_document(self, text: str, categories: list[str]) -> dict[str, Any]:
        """Classify document into categories."""
        try:
            prompt = self._build_classification_prompt(text, categories)

            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.endpoint_url}/invocations",
                    headers=self._get_headers(),
                    json={
                        "inputs": {"prompt": prompt},
                        "params": {"max_tokens": 100, "temperature": 0.0},
                    },
                    timeout=self.timeout,
                )

                response.raise_for_status()
                result = response.json()

            logger.info("Document classification completed")
            return self._parse_classification_response(result, categories)

        except Exception as e:
            logger.error(f"Error in document classification: {e}")
            raise

    async def extract_entities(self, text: str, entity_types: list[str]) -> dict[str, Any]:
        """Extract named entities from text."""
        try:
            prompt = self._build_entity_extraction_prompt(text, entity_types)

            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.endpoint_url}/invocations",
                    headers=self._get_headers(),
                    json={
                        "inputs": {"prompt": prompt},
                        "params": {"max_tokens": 1024, "temperature": 0.1},
                    },
                    timeout=self.timeout,
                )

                response.raise_for_status()
                result = response.json()

            logger.info("Entity extraction completed")
            return self._parse_entity_response(result)

        except Exception as e:
            logger.error(f"Error in entity extraction: {e}")
            raise

    async def summarize_text(self, text: str, max_length: int = 200) -> str:
        """Generate summary of text."""
        try:
            prompt = f"""Summarize the following text in {max_length} words or less:

Text:
{text}

Summary:"""

            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.endpoint_url}/invocations",
                    headers=self._get_headers(),
                    json={
                        "inputs": {"prompt": prompt},
                        "params": {"max_tokens": max_length * 2, "temperature": 0.3},
                    },
                    timeout=self.timeout,
                )

                response.raise_for_status()
                result = response.json()

            summary = result.get("predictions", [""])[0].strip()
            logger.info("Text summarization completed")
            return summary

        except Exception as e:
            logger.error(f"Error in text summarization: {e}")
            raise

    def _build_cleaning_prompt(self, raw_text: str) -> str:
        """Build prompt for simple text cleaning (no entity extraction)."""
        prompt = f"""You are a text cleaning assistant. Your task is to clean and normalize the following OCR-extracted text.

Instructions:
1. Fix obvious OCR errors and typos
2. Normalize whitespace and formatting
3. Preserve all original content and meaning
4. Return ONLY the cleaned text, without any additional formatting or metadata

Raw OCR Text:
{raw_text}

Cleaned Text:
"""
        return prompt

    def _build_enrichment_prompt(
        self, raw_text: str, context: Optional[dict[str, Any]] = None
    ) -> str:
        """Build prompt for text enrichment."""
        context_info = ""
        if context:
            context_info = f"\nAdditional Context: {context}"

        prompt = f"""You are a document processing assistant. Your task is to clean, normalize, and enrich the following OCR-extracted text.

Instructions:
1. Fix OCR errors and typos
2. Normalize formatting and whitespace
3. Identify and structure key information
4. Extract any dates, amounts, names, or important entities
5. Maintain the original meaning and content

{context_info}

Raw OCR Text:
{raw_text}

Enriched Text (as JSON):
"""
        return prompt

    def _build_classification_prompt(self, text: str, categories: list[str]) -> str:
        """Build prompt for document classification."""
        categories_str = ", ".join(categories)

        prompt = f"""Classify the following document into one of these categories: {categories_str}

Document:
{text[:1000]}  # Limit to first 1000 chars

Respond with only the category name.

Category:"""
        return prompt

    def _build_entity_extraction_prompt(self, text: str, entity_types: list[str]) -> str:
        """Build prompt for entity extraction."""
        types_str = ", ".join(entity_types)

        prompt = f"""Extract the following types of entities from the text: {types_str}

Text:
{text}

Return the entities as a JSON object with entity types as keys and lists of found entities as values.

Entities:"""
        return prompt

    def _parse_llm_response(self, response: dict[str, Any], raw_text: str) -> dict[str, Any]:
        """Parse LLM API response."""
        try:
            # Common Databricks shapes:
            # 1) {"predictions": ["<text>"]}
            # 2) {"predictions": [{"candidates": [{"message": {"content": "<text>"}}]}]}
            # 3) {"choices": [{"message": {"content": "<text>"}}]}

            enriched_text: str | None = None

            if isinstance(response.get("predictions"), list):
                first = response["predictions"][0] if response["predictions"] else None
                if isinstance(first, str):
                    enriched_text = first
                elif isinstance(first, dict):
                    # Try candidates -> message -> content
                    candidates = first.get("candidates") or []
                    if candidates and isinstance(candidates[0], dict):
                        message = candidates[0].get("message") or {}
                        content = message.get("content")
                        if isinstance(content, str):
                            enriched_text = content

            if enriched_text is None and isinstance(response.get("choices"), list):
                choice0 = response["choices"][0] if response["choices"] else None
                if isinstance(choice0, dict):
                    msg = choice0.get("message") or {}
                    content = msg.get("content")
                    if isinstance(content, str):
                        enriched_text = content

            if enriched_text is None:
                enriched_text = raw_text

            return {
                "enriched_text": enriched_text,
                "raw_llm_response": response,
                "success": True,
            }
        except Exception as e:
            logger.warning(f"Failed to parse LLM response: {e}")
            return {
                "enriched_text": raw_text,  # Fall back to raw text
                "raw_llm_response": response,
                "success": False,
                "error": str(e),
            }

    def _parse_classification_response(
        self, response: dict[str, Any], categories: list[str]
    ) -> dict[str, Any]:
        """Parse classification response."""
        predictions = response.get("predictions", ["unknown"])
        category = predictions[0].strip()

        return {"category": category, "confidence": 1.0, "all_categories": categories}

    def _parse_entity_response(self, response: dict[str, Any]) -> dict[str, Any]:
        """Parse entity extraction response."""
        predictions = response.get("predictions", [])
        try:
            import json

            entities = json.loads(predictions[0]) if predictions else {}
            return {"entities": entities, "success": True}
        except Exception as e:
            logger.warning(f"Failed to parse entity response: {e}")
            return {"entities": {}, "success": False, "error": str(e)}

    def _estimate_tokens(self, prompt: str, response: dict[str, Any]) -> int:
        """Estimate token usage (rough approximation: 1 token ≈ 4 characters)."""
        prompt_tokens = len(prompt) // 4
        response_text = str(response.get("predictions", [""]))
        response_tokens = len(response_text) // 4
        return prompt_tokens + response_tokens

