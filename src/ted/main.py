"""Main application entry point for TED."""

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from ted import __version__
from ted.api.routes import router
from ted.config import settings
from ted.utils.logging import setup_logging
from ted.utils.metrics import start_metrics_server

# Setup logging
setup_logging()

# Create FastAPI app
app = FastAPI(
    title="TED - Text Extraction Daemon",
    description="Document extraction with Amazon Textract and Databricks LLM",
    version=__version__,
    docs_url="/docs",
    redoc_url="/redoc",
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(router, prefix="/api/v1", tags=["extraction"])


@app.on_event("startup")
async def startup_event():
    """Startup event handler."""
    # Start metrics server
    start_metrics_server()


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "service": "TED - Text Extraction Daemon",
        "version": __version__,
        "status": "operational",
        "docs": "/docs",
    }


def run_server():
    """Run the server."""
    uvicorn.run(
        "ted.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.reload,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    run_server()

