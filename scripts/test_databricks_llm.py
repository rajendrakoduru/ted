import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

# Ensure repository 'src' is on sys.path for direct script execution
REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ted.config import settings
import httpx


def build_enrichment_prompt(raw_text: str) -> str:
    """Constructs a prompt instructing the LLM to return JSON-only cleaned text."""
    return (
        "Clean and normalize the following text. Correct obvious OCR errors and whitespace. "
        "Return ONLY a JSON object with a single key 'enriched_text' whose value is the cleaned text.\n\n"
        f"Text:\n{raw_text}\n\nOutput (JSON only):"
    )


def safe_parse_json(text: str) -> Any:
    """Attempts to extract and parse JSON from an LLM response."""
    try:
        cleaned = re.sub(r"```json|```", "", text).strip()
        return json.loads(cleaned)
    except Exception:
        return None


def call_databricks_llm(invocations_url: str, headers: dict, payload: dict, timeout: int):
    """Perform HTTP POST and handle potential 'unknown field' errors."""
    resp = httpx.post(invocations_url, headers=headers, json=payload, timeout=timeout)
    if resp.status_code == 400 and "unknown field" in resp.text.lower():
        print("⚠️  Endpoint rejected payload format. Retrying with chat-style 'messages' format...\n")
        prompt_text = payload.get("prompt") or payload.get("input") or payload.get("inputs") or ""
        payload = {
            "messages": [{"role": "user", "content": prompt_text}],
            "max_tokens": payload.get("max_tokens", 512),
            "temperature": payload.get("temperature", 0.0),
            "top_p": payload.get("top_p", 0.9),
        }
        resp = httpx.post(invocations_url, headers=headers, json=payload, timeout=timeout)
    return resp


def extract_output_text(data: dict) -> str:
    """Extracts model output text from foundation or custom response."""
    if "choices" in data:  # Foundation model
        choices = data["choices"]
        if choices and "message" in choices[0]:
            return choices[0]["message"].get("content", "")
    elif "predictions" in data:  # Custom model
        predictions = data.get("predictions", [])
        return predictions[0] if predictions else ""
    return ""


def main() -> None:
    parser = argparse.ArgumentParser(description="Preview or call Databricks LLM endpoint.")
    parser.add_argument(
        "text",
        nargs="?",
        default="This is a simple test of the Databricks LLM enrichment pipeline.",
        help="Input text to include in the prompt",
    )
    parser.add_argument("--call", action="store_true", help="Perform the HTTP POST to the Databricks endpoint")
    parser.add_argument("--max-tokens", type=int, default=2048, dest="max_tokens")
    parser.add_argument("--temperature", type=float, default=0.1)
    parser.add_argument("--top-p", type=float, default=0.95, dest="top_p")
    parser.add_argument(
        "--mode",
        choices=["chat", "prompt", "input", "text"],
        default="chat",
        help="Payload mode: chat (messages), prompt (prompt key), input (input key), text (inputs as raw text)",
    )
    args = parser.parse_args()

    endpoint = settings.databricks_llm_endpoint
    api_key_present = bool(settings.databricks_llm_key)
    timeout = settings.databricks_llm_timeout

    ep = (endpoint or "").rstrip("/")
    normalized = ep[:-12] if ep.lower().endswith("/invocations") else ep
    invocations_url = f"{normalized}/invocations"

    print("Databricks LLM endpoint:", endpoint)
    print("API key configured:", api_key_present)
    print("Timeout:", timeout)

    prompt = build_enrichment_prompt(args.text)

    # Build initial payload
    if args.mode == "chat":
        payload = {
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": args.max_tokens,
            "temperature": args.temperature,
            "top_p": args.top_p,
        }
    elif args.mode == "prompt":
        payload = {"prompt": prompt, "max_tokens": args.max_tokens, "temperature": args.temperature, "top_p": args.top_p}
    elif args.mode == "input":
        payload = {"input": prompt, "max_tokens": args.max_tokens, "temperature": args.temperature, "top_p": args.top_p}
    else:  # text
        payload = {"inputs": prompt, "max_tokens": args.max_tokens, "temperature": args.temperature, "top_p": args.top_p}

    headers_preview = {
        "Authorization": "Bearer <REDACTED>" if api_key_present else "<MISSING>",
        "Content-Type": "application/json",
    }

    if not args.call:
        print("\n--- Request Preview (no network call) ---")
        print("POST", invocations_url)
        print("Headers:\n", json.dumps(headers_preview, indent=2))
        print("Payload keys:", list(payload.keys()))
        print("Prompt length:", len(prompt))
        print("Payload JSON size (approx chars):", len(json.dumps(payload)))
        print("\nPrompt preview:\n", prompt[:800])
        print("\nNote: use --call to actually send the request.")
        return

    if not api_key_present:
        print("API key is not configured. Set TED_DATABRICKS_LLM_KEY in your environment.")
        sys.exit(1)

    headers = {
        "Authorization": f"Bearer {settings.databricks_llm_key}",
        "Content-Type": "application/json",
    }

    print("\n--- Performing HTTP call ---")
    print("POST", invocations_url)

    try:
        resp = call_databricks_llm(invocations_url, headers, payload, timeout)
        print("Status:", resp.status_code)
        resp.raise_for_status()

        data = resp.json()
        output_text = extract_output_text(data)
        enriched_text = None

        parsed = safe_parse_json(output_text)
        if isinstance(parsed, dict):
            enriched_text = parsed.get("enriched_text")

        print("\n--- Response ---")
        if enriched_text:
            print("Parsed enriched_text:\n", enriched_text[:2000])
        else:
            print("Raw model output (truncated):\n", str(output_text)[:2000])

    except httpx.HTTPError as e:
        print("Request failed:", str(e))
        if "resp" in locals():
            try:
                print("Response body:", resp.text[:1000])
            except Exception:
                pass


if __name__ == "__main__":
    main()
