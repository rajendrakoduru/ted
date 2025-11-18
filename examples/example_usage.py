"""Example usage of TED Python SDK."""

import asyncio
from pathlib import Path

from ted.sdk import TEDClient


async def async_example():
    """Example of async TED client usage."""
    print("=" * 60)
    print("TED SDK - Async Example")
    print("=" * 60)

    # Initialize client
    async with TEDClient(base_url="http://localhost:8001") as client:
        # Check health
        print("\n1. Checking service health...")
        health = await client.health_check()
        print(f"   Status: {health['status']}")
        print(f"   Version: {health['version']}")

        # Example document path (replace with actual file)
        doc_path = "sample_document.pdf"

        if Path(doc_path).exists():
            print(f"\n2. Submitting document: {doc_path}")

            # Extract document with wait
            result = await client.extract_document(
                file_path=doc_path,
                user_id="example-user",
                enable_llm_enrichment=True,
                wait_for_completion=True,
            )

            print(f"\n3. Extraction completed!")
            print(f"   Request ID: {result['request_id']}")
            print(f"   Status: {result['status']}")
            print(f"   Pages: {result['total_pages']}")
            print(f"   Processing Time: {result['processing_time_seconds']:.2f}s")
            print(f"   Total Cost: ${result['total_cost_usd']:.4f}")
            print(f"\n   Extracted Text Preview:")
            print(f"   {result['extracted_text'][:500]}...")

            # Get detailed result with pages
            print(f"\n4. Getting detailed result...")
            detailed = await client.get_result(result["request_id"], include_pages=True)

            print(f"   Pages breakdown:")
            for page in detailed["pages"][:3]:  # Show first 3 pages
                print(f"   - Page {page['page_number']}: "
                      f"Confidence {page['confidence']:.2%}, "
                      f"OCR {page['ocr_time']:.2f}s, "
                      f"LLM {page['llm_time']:.2f}s")

            # Get costs
            print(f"\n5. Getting cost summary...")
            costs = await client.get_costs("example-user")
            print(f"   Total Requests: {costs['total_requests']}")
            print(f"   Total Cost: ${costs['total_cost_usd']:.4f}")
            print(f"   Textract Cost: ${costs['textract_cost_usd']:.4f}")
            print(f"   LLM Cost: ${costs['llm_cost_usd']:.4f}")

        else:
            print(f"   Sample document not found: {doc_path}")
            print("   Skipping extraction example")

    print("\n" + "=" * 60)
    print("Example completed!")
    print("=" * 60)


def sync_example():
    """Example of synchronous TED client usage."""
    from ted.sdk.client import TEDClientSync

    print("=" * 60)
    print("TED SDK - Synchronous Example")
    print("=" * 60)

    with TEDClientSync(base_url="http://localhost:8001") as client:
        # Check health
        print("\n1. Checking service health...")
        health = client.health_check()
        print(f"   Status: {health['status']}")

        # Example: Submit without waiting
        doc_path = "sample_document.pdf"

        if Path(doc_path).exists():
            print(f"\n2. Submitting document (async mode): {doc_path}")

            # Submit without waiting
            response = client.extract_document(
                file_path=doc_path,
                user_id="example-user",
                wait_for_completion=False,
            )

            request_id = response["request_id"]
            print(f"   Request ID: {request_id}")
            print(f"   Status: {response['status']}")

            # Poll for status
            print(f"\n3. Polling for status...")
            import time

            for i in range(10):
                status = client.get_status(request_id)
                print(f"   Attempt {i+1}: {status['status']} "
                      f"({status['pages_processed']}/{status.get('total_pages', '?')} pages)")

                if status["status"] in ["completed", "failed"]:
                    break

                time.sleep(2)

            # Get result if completed
            if status["status"] == "completed":
                print(f"\n4. Fetching result...")
                result = client.get_result(request_id)
                print(f"   Extracted {len(result['extracted_text'])} characters")
        else:
            print(f"   Sample document not found: {doc_path}")

    print("\n" + "=" * 60)
    print("Example completed!")
    print("=" * 60)


if __name__ == "__main__":
    # Run async example
    asyncio.run(async_example())

    print("\n\n")

    # Run sync example
    # sync_example()

