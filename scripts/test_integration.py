"""Integration test for Textract + Databricks LLM pipeline (no database)."""

import argparse
import asyncio
import json
import sys
from pathlib import Path

# Ensure repository 'src' is on sys.path for direct script execution
REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ted.config import settings
from ted.services.databricks_llm_service import DatabricksLLMService
from ted.services.textract_service import TextractService


def load_page_as_image_bytes(path: Path, page: int = 1) -> bytes:
    """Load an image from disk as bytes, or render a PDF page to PNG bytes using PyMuPDF."""
    suffix = path.suffix.lower()
    if suffix in {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}:
        return path.read_bytes()

    if suffix == ".pdf":
        try:
            import fitz  # PyMuPDF
        except ImportError as e:
            raise RuntimeError(
                "PyMuPDF is required to render PDF pages. Install with: pip install pymupdf"
            ) from e
        doc = fitz.open(path)
        try:
            idx = max(0, min(len(doc) - 1, page - 1))
            pix = doc[idx].get_pixmap(matrix=fitz.Matrix(2, 2))  # ~144 dpi
            return pix.tobytes("png")
        finally:
            doc.close()

    raise ValueError(f"Unsupported file type: {suffix}")


async def run_integration_test(file_path: Path, page: int, skip_llm: bool) -> None:
    """Run Textract OCR + Databricks LLM enrichment on a single page."""
    print("=== TED Integration Test (Textract + Databricks LLM) ===\n")
    print(f"File: {file_path.name}")
    print(f"Page: {page}")
    print(f"AWS Region: {settings.aws_region}")
    print(f"Textract Mode: {settings.textract_mode.value}")
    print(f"Databricks Endpoint: {settings.databricks_llm_endpoint}")
    print(f"Skip LLM: {skip_llm}\n")

    # Step 1: Textract OCR
    print("--- Step 1: Textract OCR ---")
    textract_svc = TextractService()
    img_bytes = load_page_as_image_bytes(file_path, page=page)

    ocr_result = await textract_svc.extract_text_from_image(img_bytes, page_number=page)
    raw_text = ocr_result.get("raw_text", "")
    confidence = ocr_result.get("confidence", 0.0)
    ocr_time = ocr_result.get("processing_time", 0.0)
    lines_count = len(ocr_result.get("lines", []))

    print(f"Lines detected: {lines_count}")
    print(f"Avg confidence: {confidence:.2f}")
    print(f"OCR time (s): {ocr_time:.2f}")
    print(f"\nRaw text (full):\n{raw_text}\n")

    if skip_llm:
        print("Skipping LLM enrichment (--skip-llm flag set).")
        return

    # Step 2: Databricks LLM text cleaning
    print("--- Step 2: Databricks LLM Text Cleaning ---")
    llm_svc = DatabricksLLMService()

    try:
        llm_result = await llm_svc.clean_text(
            raw_text=raw_text,
            page_number=page,
        )
        cleaned_text = llm_result.get("enriched_text", "")
        llm_time = llm_result.get("processing_time", 0.0)
        estimated_tokens = llm_result.get("estimated_tokens", 0)

        print(f"LLM time (s): {llm_time:.2f}")
        print(f"Estimated tokens: {estimated_tokens}")
        print(f"\nCleaned text (full):\n{cleaned_text}\n")

        # Summary
        print("--- Summary ---")
        print(f"Total processing time: {ocr_time + llm_time:.2f}s")
        print(f"OCR confidence: {confidence:.2f}")
        print(f"Raw text length: {len(raw_text)} chars")
        print(f"Cleaned text length: {len(cleaned_text)} chars")

    except Exception as e:
        print(f"LLM text cleaning failed: {e}")
        import traceback
        traceback.print_exc()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Integration test: Textract OCR + Databricks LLM enrichment (no DB)"
    )
    parser.add_argument("file", help="Path to an image or PDF file")
    parser.add_argument("--page", type=int, default=1, help="PDF page number (1-based)")
    parser.add_argument(
        "--skip-llm",
        action="store_true",
        help="Skip LLM enrichment step (only run Textract OCR)",
    )
    args = parser.parse_args()

    path = Path(args.file)
    if not path.exists():
        print(f"File not found: {path}")
        sys.exit(1)

    asyncio.run(run_integration_test(path, args.page, args.skip_llm))


if __name__ == "__main__":
    main()
