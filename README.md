# TED - Text Extraction Daemon

**TED** is a production-grade document extraction and processing system that leverages **Amazon Textract** for OCR and **Databricks LLM** for intelligent text enrichment, cleaning, and analysis.

## 🚀 Features

- **Multi-format Document Support**: PDF, PNG, JPG, TIFF, and more
- **Layout-Aware OCR**: Amazon Textract for high-accuracy text extraction with bounding boxes, tables, and forms
- **LLM Enhancement**: Databricks Model Serving for text cleanup, enrichment, and semantic analysis
- **Page-by-Page Processing**: Asynchronous workflow powered by LangGraph
- **Cost Tracking**: Real-time tracking of AWS Textract and LLM inference costs
- **Database Persistence**: PostgreSQL for structured data storage
- **Multiple Interfaces**: 
  - FastAPI HTTP REST API
  - Python SDK
  - MCP 2.0 Server for AI assistant integration
- **Observability**: Prometheus metrics, structured JSON logging, and correlation IDs
- **Containerized Deployment**: Docker and docker-compose for easy deployment

## 📋 Architecture

TED uses **LangGraph** to orchestrate the extraction workflow:

```
Document Upload → Initialize → Split Pages → Process Page (OCR + LLM) → Aggregate → Finalize
                                               ↑                             |
                                               └─────────────────────────────┘
                                                  (Loop for each page)
```

### Core Components

1. **Extraction Engine**: LangGraph workflow orchestrating the entire pipeline
2. **OCR Service**: Amazon Textract integration with async support
3. **LLM Service**: Databricks Model Serving for text enrichment
4. **Database Layer**: PostgreSQL with SQLAlchemy ORM
5. **API Layer**: FastAPI REST endpoints
6. **Python SDK**: Async/sync client library
7. **MCP Server**: Integration with AI assistants

## 🛠️ Technology Stack

- **Python 3.12+**
- **FastAPI** - Web framework
- **LangChain & LangGraph** - Workflow orchestration
- **Amazon Textract** - OCR service
- **Databricks Model Serving** - LLM inference
- **PostgreSQL** - Database
- **SQLAlchemy & Alembic** - ORM and migrations
- **PyMuPDF** - PDF processing
- **Prometheus** - Metrics
- **Docker** - Containerization

## 📦 Installation

### Prerequisites

- Python 3.12+
- Poetry
- PostgreSQL 14+
- Docker & Docker Compose (for containerized deployment)
- AWS Account with Textract access
- Databricks workspace with LLM endpoint

### Local Development Setup

1. **Clone the repository**:
```bash
git clone <repository-url>
cd ted
```

2. **Install dependencies using Poetry**:
   - If you don't have Poetry installed:
     ```bash
     python -m pip install poetry
     ```
   - Install project dependencies:
     ```bash
     python -m poetry install
     ```
   - Set up the virtual environment:
     ```bash
     # Create and use a Python virtual environment
     python -m poetry env use python
     
     # Activate the virtual environment
     # On Windows:
     .venv\Scripts\activate.bat
     
     # On macOS/Linux:
     # source .venv/bin/activate
     ```

3. **Verify Python Environment**:
   ```bash
   python --version  # Should show Python 3.12+
   pip list  # Should show project dependencies
   ```

4. **Set up PostgreSQL**:
```bash
# Using Docker
docker run -d \
  --name ted-postgres \
  -e POSTGRES_DB=ted \
  -e POSTGRES_USER=ted \
  -e POSTGRES_PASSWORD=your_password \
  -p 5432:5432 \
  postgres:16-alpine
```

4. **Configure environment variables**:
```bash
cp .env.example .env
# Edit .env with your configuration
```

5. **Run database migrations**:
   ```bash
   poetry run alembic upgrade head
   ```

## 🧪 Testing

### Running Integration Tests

1. **Environment Setup**:
   - Ensure your `.env` file is properly configured with:
     - AWS credentials for Textract
     - Databricks LLM endpoint and key
     - Database connection details

2. **Run the Integration Test**:
   ```bash
   # Test with the sample PDF
   python scripts/test_integration.py sample_data/image-based-pdf-sample.pdf
   
   # Test a specific page (for multi-page PDFs)
   python scripts/test_integration.py sample_data/image-based-pdf-sample.pdf --page 1
   
   # Skip LLM processing (only run Textract OCR)
   python scripts/test_integration.py sample_data/image-based-pdf-sample.pdf --skip-llm
   ```

3. **Test Database Connection**:
   ```bash
   python scripts/test_db_connection.py
   ```
   This will verify:
   - Database connectivity
   - TED schema existence
   - Table structures

### Common Issues and Solutions

1. **Poetry Command Not Found**:
   - Use `python -m poetry` instead of just `poetry`
   - Or add Poetry to your system PATH

2. **Missing Dependencies**:
   ```bash
   # If you encounter missing packages
   python -m pip install pydantic pydantic-settings boto3 asyncpg sqlalchemy python-dotenv
   ```

3. **Database Connection Issues**:
   - Verify PostgreSQL is running
   - Check `.env` for correct credentials
   - Ensure the TED schema exists (run `create_schema_and_tables.sql` if needed)

4. **AWS Credentials**:
   - Ensure AWS credentials are configured in your environment
   - Set `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` in `.env`
   - Or configure using `aws configure`

6. **Start the server**:
```bash
poetry run ted-server
```

The API will be available at `http://localhost:8001`

API documentation: `http://localhost:8001/docs`

### Docker Deployment

1. **Configure environment variables**:
```bash
# Edit docker-compose.yml with your AWS and Databricks credentials
```

2. **Start all services**:
```bash
docker-compose up -d
```

3. **Run migrations**:
```bash
docker-compose run migrations
```

4. **Check health**:
```bash
curl http://localhost:8001/api/v1/health
```

## 🔧 Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `TED_ENV_TYPE` | Environment type (local/dev/prod) | `local` |
| `TED_AWS_REGION` | AWS region | `us-east-1` |
| `TED_TEXTRACT_MODE` | Textract mode (detect_document_text/analyze_document) | `analyze_document` |
| `TED_TEXTRACT_S3_BUCKET` | S3 bucket for temp files | `ted-temp-docs` |
| `TED_DATABRICKS_LLM_ENDPOINT` | Databricks LLM endpoint URL | *required* |
| `TED_DATABRICKS_LLM_KEY` | Databricks API key | *required* |
| `TED_DB_HOST` | PostgreSQL host | `localhost` |
| `TED_DB_PORT` | PostgreSQL port | `5432` |
| `TED_DB_NAME` | Database name | `ted` |
| `TED_DB_USER` | Database user | `ted` |
| `TED_DB_PASSWORD` | Database password | *required* |

See `.env.example` for a complete list of configuration options.

## 📚 Usage

### HTTP API

#### Extract Document

```bash
curl -X POST http://localhost:8001/api/v1/extract \
  -F "file=@document.pdf" \
  -F "user_id=your-user-id" \
  -F "enable_llm_enrichment=true"
```

Response:
```json
{
  "request_id": "550e8400-e29b-41d4-a716-446655440000",
  "correlation_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
  "status": "pending",
  "message": "Extraction request accepted and processing"
}
```

#### Check Status

```bash
curl http://localhost:8001/api/v1/status/{request_id}
```

#### Get Result

```bash
curl http://localhost:8001/api/v1/result/{request_id}?include_pages=true
```

#### Get User Costs

```bash
curl http://localhost:8001/api/v1/costs/{user_id}
```

### Python SDK

#### Async Usage

```python
import asyncio
from ted.sdk import TEDClient

async def main():
    async with TEDClient(base_url="http://localhost:8001") as client:
        # Extract document and wait for completion
        result = await client.extract_document(
            file_path="document.pdf",
            user_id="my-user-id",
            wait_for_completion=True
        )
        
        print(f"Extracted text: {result['extracted_text']}")
        print(f"Total cost: ${result['total_cost_usd']:.4f}")
        print(f"Pages processed: {result['total_pages']}")

asyncio.run(main())
```

#### Synchronous Usage

```python
from ted.sdk.client import TEDClientSync

with TEDClientSync(base_url="http://localhost:8001") as client:
    # Submit extraction request
    response = client.extract_document(
        file_path="document.pdf",
        wait_for_completion=False
    )
    
    request_id = response["request_id"]
    
    # Check status
    status = client.get_status(request_id)
    print(f"Status: {status['status']}")
    
    # Get result when complete
    if status['status'] == 'completed':
        result = client.get_result(request_id, include_pages=True)
        print(result['extracted_text'])
```

### MCP Server Integration

TED provides an MCP 2.0 server for integration with AI assistants like Claude.

#### Start MCP Server

```bash
poetry run ted-mcp
```

#### Available MCP Tools

1. **extract_document**: Extract text from a document
2. **get_extraction_status**: Check extraction status
3. **get_extraction_result**: Get extraction results
4. **get_user_costs**: Get cost summary

#### MCP Configuration

Add to your MCP client configuration:

```json
{
  "mcpServers": {
    "ted": {
      "command": "poetry",
      "args": ["run", "ted-mcp"],
      "cwd": "/path/to/ted"
    }
  }
}
```

## 📊 Monitoring and Observability

### Prometheus Metrics

Metrics are exposed on port `9090` (configurable):

- `ted_requests_total` - Total extraction requests
- `ted_requests_in_progress` - Requests currently processing
- `ted_pages_processed_total` - Total pages processed
- `ted_ocr_latency_seconds` - OCR processing latency
- `ted_llm_latency_seconds` - LLM processing latency
- `ted_cost_usd_total` - Total costs by service
- `ted_errors_total` - Total errors by type

### Structured Logging

TED uses JSON structured logging in production:

```json
{
  "timestamp": "2025-10-07T10:30:45.123Z",
  "level": "INFO",
  "logger": "ted.workflows.extraction_graph",
  "correlation_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
  "message": "Processing page 1/5",
  "page": 1,
  "total": 5
}
```

### Cost Tracking

All Textract and LLM calls are tracked with per-user attribution:

- Textract: ~$0.0015 per page (Analyze Document)
- Databricks LLM: Configured per 1k tokens

Query costs via API:
```bash
curl http://localhost:8001/api/v1/costs/{user_id}
```

## 🔐 Security Considerations

- **IAM Roles**: Use fine-grained IAM roles for Textract access
- **Secrets Management**: Store credentials in AWS Secrets Manager or environment variables
- **HTTPS**: Always use HTTPS in production
- **API Authentication**: Enable `TED_ENABLE_AUTH` for production
- **Temporary Storage**: Documents are automatically cleaned up after processing
- **Rate Limiting**: Per-user rate limits configurable in database

## 🧪 Development

### Run Tests

```bash
poetry run pytest
```

### Code Formatting

```bash
poetry run black src/
poetry run ruff check src/
```

### Type Checking

```bash
poetry run mypy src/
```

### Database Migrations

Create a new migration:
```bash
poetry run alembic revision --autogenerate -m "Description"
```

Apply migrations:
```bash
poetry run alembic upgrade head
```

Rollback:
```bash
poetry run alembic downgrade -1
```

## 📈 Performance

- **Concurrent Processing**: Up to 5 pages processed simultaneously (configurable)
- **Async Operations**: Fully asynchronous pipeline for maximum throughput
- **Retry Logic**: Automatic retries with exponential backoff for transient failures
- **State Management**: LangGraph provides checkpointing and resumability

### Benchmarks

| Document Type | Pages | Processing Time | Cost (USD) |
|---------------|-------|-----------------|------------|
| Simple PDF    | 10    | ~45s            | $0.095     |
| Complex PDF   | 50    | ~3.5min         | $0.475     |
| Scanned Image | 1     | ~8s             | $0.010     |

*Times include both OCR and LLM enrichment. Costs based on default configuration.*

## 🤝 Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## 📝 License

[Add your license here]

## 🙏 Acknowledgments

- **Amazon Textract** for high-quality OCR
- **Databricks** for LLM serving infrastructure
- **LangGraph** for workflow orchestration
- **FastAPI** for the web framework

## 📧 Support

For issues, questions, or feature requests, please open an issue on GitHub.

---

**TED** - Extracting intelligence from documents, one page at a time. 🚀

