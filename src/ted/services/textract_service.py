"""Amazon Textract OCR service."""

import asyncio
import time
from typing import Any, Optional

import boto3
from botocore.exceptions import ClientError
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from ted.config import TextractMode, settings
from ted.utils.logging import get_logger
from ted.utils.metrics import OCR_LATENCY, record_page_processed, track_time

logger = get_logger(__name__)


class TextractService:
    """Service for Amazon Textract OCR operations."""

    def __init__(self):
        """Initialize Textract service."""
        self.client = boto3.client(
            "textract",
            region_name=settings.aws_region,
            aws_access_key_id=settings.aws_access_key_id,
            aws_secret_access_key=settings.aws_secret_access_key,
            aws_session_token=settings.aws_session_token,
        )
        self.s3_client = boto3.client(
            "s3",
            region_name=settings.aws_region,
            aws_access_key_id=settings.aws_access_key_id,
            aws_secret_access_key=settings.aws_secret_access_key,
            aws_session_token=settings.aws_session_token,
        )

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type(ClientError),
    )
    async def extract_text_from_image(
        self, image_bytes: bytes, page_number: int
    ) -> dict[str, Any]:
        """Extract text from image using Textract."""
        with track_time(OCR_LATENCY) as timing:
            try:
                if settings.textract_mode == TextractMode.DETECT_TEXT:
                    response = await asyncio.to_thread(
                        self.client.detect_document_text, Document={"Bytes": image_bytes}
                    )
                else:
                    # AnalyzeDocument for richer extraction (tables, forms)
                    response = await asyncio.to_thread(
                        self.client.analyze_document,
                        Document={"Bytes": image_bytes},
                        FeatureTypes=["TABLES", "FORMS"],
                    )

                # Extract text and metadata
                result = self._parse_textract_response(response, page_number)
                result["processing_time"] = timing["duration"]

                record_page_processed("textract")

                logger.info(
                    f"Textract OCR completed for page {page_number} in {timing['duration']:.2f}s",
                    extra={
                        "page_number": page_number,
                        "blocks": len(response.get("Blocks", [])),
                        "duration": timing["duration"],
                    },
                )

                return result

            except ClientError as e:
                logger.error(
                    f"Textract API error for page {page_number}: {e}",
                    extra={"page_number": page_number, "error": str(e)},
                )
                raise
            except Exception as e:
                logger.error(
                    f"Unexpected error in Textract for page {page_number}: {e}",
                    extra={"page_number": page_number, "error": str(e)},
                )
                raise

    async def extract_text_from_s3(
        self, bucket: str, key: str, page_number: int
    ) -> dict[str, Any]:
        """Extract text from S3 document using Textract."""
        with track_time(OCR_LATENCY) as timing:
            try:
                if settings.textract_mode == TextractMode.DETECT_TEXT:
                    response = await asyncio.to_thread(
                        self.client.detect_document_text,
                        Document={"S3Object": {"Bucket": bucket, "Name": key}},
                    )
                else:
                    response = await asyncio.to_thread(
                        self.client.analyze_document,
                        Document={"S3Object": {"Bucket": bucket, "Name": key}},
                        FeatureTypes=["TABLES", "FORMS"],
                    )

                result = self._parse_textract_response(response, page_number)
                result["processing_time"] = timing["duration"]

                record_page_processed("textract")

                logger.info(
                    f"Textract OCR completed for S3 page {page_number} in {timing['duration']:.2f}s",
                    extra={"bucket": bucket, "key": key, "duration": timing["duration"]},
                )

                return result

            except ClientError as e:
                logger.error(f"Textract S3 API error: {e}")
                raise

    async def start_async_extraction(self, bucket: str, key: str) -> str:
        """Start asynchronous Textract job for large documents."""
        try:
            if settings.textract_mode == TextractMode.DETECT_TEXT:
                response = await asyncio.to_thread(
                    self.client.start_document_text_detection,
                    DocumentLocation={"S3Object": {"Bucket": bucket, "Name": key}},
                    NotificationChannel={
                        "RoleArn": settings.textract_role_arn,
                        "SNSTopicArn": f"arn:aws:sns:{settings.aws_region}:textract-notifications",
                    }
                    if settings.textract_role_arn
                    else None,
                )
            else:
                response = await asyncio.to_thread(
                    self.client.start_document_analysis,
                    DocumentLocation={"S3Object": {"Bucket": bucket, "Name": key}},
                    FeatureTypes=["TABLES", "FORMS"],
                    NotificationChannel={
                        "RoleArn": settings.textract_role_arn,
                        "SNSTopicArn": f"arn:aws:sns:{settings.aws_region}:textract-notifications",
                    }
                    if settings.textract_role_arn
                    else None,
                )

            job_id = response["JobId"]
            logger.info(f"Started async Textract job: {job_id}")
            return job_id

        except ClientError as e:
            logger.error(f"Failed to start async Textract job: {e}")
            raise

    async def get_async_extraction_result(self, job_id: str) -> dict[str, Any]:
        """Get results from asynchronous Textract job."""
        max_attempts = 60
        attempt = 0

        while attempt < max_attempts:
            try:
                if settings.textract_mode == TextractMode.DETECT_TEXT:
                    response = await asyncio.to_thread(
                        self.client.get_document_text_detection, JobId=job_id
                    )
                else:
                    response = await asyncio.to_thread(
                        self.client.get_document_analysis, JobId=job_id
                    )

                status = response["JobStatus"]

                if status == "SUCCEEDED":
                    logger.info(f"Async Textract job {job_id} completed successfully")
                    return self._parse_textract_response(response, 0)
                elif status == "FAILED":
                    error = response.get("StatusMessage", "Unknown error")
                    logger.error(f"Async Textract job {job_id} failed: {error}")
                    raise RuntimeError(f"Textract job failed: {error}")
                elif status == "IN_PROGRESS":
                    await asyncio.sleep(5)
                    attempt += 1
                else:
                    logger.warning(f"Unexpected job status: {status}")
                    await asyncio.sleep(5)
                    attempt += 1

            except ClientError as e:
                logger.error(f"Error checking Textract job {job_id}: {e}")
                raise

        raise TimeoutError(f"Textract job {job_id} timed out after {max_attempts * 5}s")

    def _parse_textract_response(
        self, response: dict[str, Any], page_number: int
    ) -> dict[str, Any]:
        """Parse Textract API response."""
        blocks = response.get("Blocks", [])

        # Extract text lines
        lines = []
        words = []
        tables = []
        forms = []
        bounding_boxes = []

        for block in blocks:
            block_type = block.get("BlockType")

            if block_type == "LINE":
                lines.append(
                    {
                        "text": block.get("Text", ""),
                        "confidence": block.get("Confidence", 0.0),
                        "geometry": block.get("Geometry", {}),
                    }
                )
                bounding_boxes.append(
                    {
                        "type": "LINE",
                        "text": block.get("Text", ""),
                        "box": block.get("Geometry", {}).get("BoundingBox", {}),
                    }
                )

            elif block_type == "WORD":
                words.append(
                    {
                        "text": block.get("Text", ""),
                        "confidence": block.get("Confidence", 0.0),
                        "geometry": block.get("Geometry", {}),
                    }
                )

            elif block_type == "TABLE":
                tables.append(self._parse_table(block, blocks))

            elif block_type == "KEY_VALUE_SET":
                if block.get("EntityTypes") == ["KEY"]:
                    forms.append(self._parse_form_field(block, blocks))

        # Concatenate all line text
        raw_text = "\n".join([line["text"] for line in lines])

        # Calculate average confidence
        confidences = [line["confidence"] for line in lines if line["confidence"] > 0]
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0

        return {
            "raw_text": raw_text,
            "lines": lines,
            "words": words,
            "tables": tables,
            "forms": forms,
            "bounding_boxes": bounding_boxes,
            "confidence": avg_confidence,
            "page_number": page_number,
            "textract_response": response,
        }

    def _parse_table(self, table_block: dict[str, Any], all_blocks: list[dict]) -> dict[str, Any]:
        """Parse table from Textract blocks."""
        # Simplified table parsing
        return {
            "id": table_block.get("Id"),
            "confidence": table_block.get("Confidence", 0.0),
            "geometry": table_block.get("Geometry", {}),
            # Full table parsing would require relationship traversal
        }

    def _parse_form_field(
        self, key_block: dict[str, Any], all_blocks: list[dict]
    ) -> dict[str, Any]:
        """Parse form field from Textract blocks."""
        # Simplified form parsing
        return {
            "id": key_block.get("Id"),
            "confidence": key_block.get("Confidence", 0.0),
            # Full form parsing would require relationship traversal
        }

