"""MCP 2.0 Server implementation for TED."""

import asyncio
import json
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

from ted.sdk.client import TEDClient
from ted.utils.logging import get_logger, setup_logging

logger = get_logger(__name__)

# Setup logging
setup_logging()

# Create MCP server
server = Server("ted-mcp-server")

# Initialize TED client
ted_client = TEDClient(base_url="http://localhost:8001")


@server.list_tools()
async def list_tools() -> list[Tool]:
    """List available MCP tools."""
    return [
        Tool(
            name="extract_document",
            description="Extract text from a document using TED (Text Extraction Daemon). "
            "Supports PDF and image files. Uses Amazon Textract for OCR and "
            "Databricks LLM for text enrichment.",
            inputSchema={
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "Path to the document file to extract",
                    },
                    "user_id": {
                        "type": "string",
                        "description": "Optional user ID for tracking and cost attribution",
                    },
                    "enable_llm_enrichment": {
                        "type": "boolean",
                        "description": "Enable LLM enrichment for text cleanup and enhancement",
                        "default": True,
                    },
                    "wait_for_completion": {
                        "type": "boolean",
                        "description": "Wait for extraction to complete before returning",
                        "default": True,
                    },
                },
                "required": ["file_path"],
            },
        ),
        Tool(
            name="get_extraction_status",
            description="Get the status of a TED extraction request",
            inputSchema={
                "type": "object",
                "properties": {
                    "request_id": {
                        "type": "string",
                        "description": "The extraction request ID",
                    }
                },
                "required": ["request_id"],
            },
        ),
        Tool(
            name="get_extraction_result",
            description="Get the result of a completed TED extraction",
            inputSchema={
                "type": "object",
                "properties": {
                    "request_id": {
                        "type": "string",
                        "description": "The extraction request ID",
                    },
                    "include_pages": {
                        "type": "boolean",
                        "description": "Include per-page extraction details",
                        "default": False,
                    },
                },
                "required": ["request_id"],
            },
        ),
        Tool(
            name="get_user_costs",
            description="Get cost summary for a user's TED usage",
            inputSchema={
                "type": "object",
                "properties": {
                    "user_id": {
                        "type": "string",
                        "description": "The user ID",
                    }
                },
                "required": ["user_id"],
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    """Handle MCP tool calls."""
    try:
        if name == "extract_document":
            file_path = arguments["file_path"]
            user_id = arguments.get("user_id")
            enable_llm = arguments.get("enable_llm_enrichment", True)
            wait = arguments.get("wait_for_completion", True)

            logger.info(
                f"MCP: Extracting document: {file_path}",
                extra={"file_path": file_path, "wait": wait},
            )

            result = await ted_client.extract_document(
                file_path=file_path,
                user_id=user_id,
                enable_llm_enrichment=enable_llm,
                wait_for_completion=wait,
            )

            if wait and "extracted_text" in result:
                # Return extracted text if completed
                response = {
                    "status": "completed",
                    "request_id": result["request_id"],
                    "extracted_text": result["extracted_text"],
                    "pages": result["total_pages"],
                    "cost_usd": result["total_cost_usd"],
                    "processing_time_seconds": result["processing_time_seconds"],
                }
            else:
                # Return request info if not waiting
                response = {
                    "status": "submitted",
                    "request_id": result["request_id"],
                    "correlation_id": result["correlation_id"],
                    "message": "Extraction request submitted. Use get_extraction_status to check progress.",
                }

            return [TextContent(type="text", text=json.dumps(response, indent=2))]

        elif name == "get_extraction_status":
            request_id = arguments["request_id"]

            logger.info(f"MCP: Getting status for request: {request_id}")

            result = await ted_client.get_status(request_id)

            return [TextContent(type="text", text=json.dumps(result, indent=2, default=str))]

        elif name == "get_extraction_result":
            request_id = arguments["request_id"]
            include_pages = arguments.get("include_pages", False)

            logger.info(f"MCP: Getting result for request: {request_id}")

            result = await ted_client.get_result(request_id, include_pages)

            return [TextContent(type="text", text=json.dumps(result, indent=2, default=str))]

        elif name == "get_user_costs":
            user_id = arguments["user_id"]

            logger.info(f"MCP: Getting costs for user: {user_id}")

            result = await ted_client.get_costs(user_id)

            return [TextContent(type="text", text=json.dumps(result, indent=2, default=str))]

        else:
            raise ValueError(f"Unknown tool: {name}")

    except Exception as e:
        logger.error(f"MCP tool error: {e}", exc_info=True)
        error_response = {"error": str(e), "tool": name}
        return [TextContent(type="text", text=json.dumps(error_response, indent=2))]


async def run_mcp_server():
    """Run the MCP server."""
    logger.info("Starting TED MCP server...")

    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options(),
        )


def main():
    """Entry point for MCP server."""
    asyncio.run(run_mcp_server())


if __name__ == "__main__":
    main()

