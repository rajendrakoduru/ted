import argparse
import asyncio
import sys
from pathlib import Path
from typing import Optional

# Ensure repository 'src' is on sys.path for direct script execution
REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ted.config import TextractMode, settings
from ted.services.textract_service import TextractService


def load_page_as_image_bytes(path: Path, page: int = 1) -> bytes:
    """Load an image from disk as bytes, or render a PDF page to PNG bytes using PyMuPDF.
    Supports: .png .jpg .jpeg .tiff .bmp and .pdf (first page by default or --page N).
    """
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


async def run_textract(file_path: Path, page: int) -> None:
    print("AWS Region:", settings.aws_region)
    print("Textract mode:", settings.textract_mode.value if isinstance(settings.textract_mode, TextractMode) else settings.textract_mode)
    missing = []
    if not settings.aws_access_key_id:
        missing.append("TED_AWS_ACCESS_KEY_ID")
    if not settings.aws_secret_access_key:
        missing.append("TED_AWS_SECRET_ACCESS_KEY")
    if not settings.aws_region:
        missing.append("TED_AWS_REGION")
    if missing:
        print("Missing required environment variables:", ", ".join(missing))
        print("Set them in your .env before running this script.")
        return

    svc = TextractService()
    img_bytes = load_page_as_image_bytes(file_path, page=page)

    print(f"\nCalling Textract on {file_path.name} (page {page})...")
    result = await svc.extract_text_from_image(img_bytes, page_number=page)

    lines = result.get("lines", [])
    raw_text = result.get("raw_text", "")
    conf = result.get("confidence", 0.0)
    proc_time = result.get("processing_time", 0.0)

    print("\n=== Textract Result ===")
    print("Lines:", len(lines))
    print("Avg confidence:", f"{conf:.2f}")
    print("Processing time (s):", f"{proc_time:.2f}")
    print("\nRaw text (truncated to 1500 chars):\n")
    print(raw_text[:1500])


def main() -> None:
    parser = argparse.ArgumentParser(description="Test AWS Textract via TextractService")
    parser.add_argument("file", help="Path to an image or PDF file")
    parser.add_argument("--page", type=int, default=1, help="PDF page number (1-based)")
    args = parser.parse_args()

    path = Path(args.file)
    if not path.exists():
        print(f"File not found: {path}")
        sys.exit(1)

    asyncio.run(run_textract(path, args.page))


if __name__ == "__main__":
    main()
