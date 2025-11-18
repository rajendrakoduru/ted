# TED Architecture Document

## System Architecture

TED is built as a modular, event-driven document processing system with the following key architectural decisions:

### 1. LangGraph Workflow Orchestration

**Why LangGraph?**
- **State Management**: Built-in state handling for complex multi-step workflows
- **Error Recovery**: Automatic checkpointing and resumability
- **Branching Logic**: Easy conditional flows based on document type, size, or processing status
- **Observability**: Native integration with LangSmith for workflow monitoring
- **Extensibility**: Easy to add new processing nodes (e.g., translation, classification)

**Workflow Graph:**
```
┌──────────────┐
│  Initialize  │
└──────┬───────┘
       │
       ▼
┌──────────────┐
│ Split Pages  │
└──────┬───────┘
       │
       ▼
┌──────────────────┐
│  Process Page    │◄──┐
│  (OCR + LLM)     │   │
└──────┬───────────┘   │
       │               │
       ▼               │
┌──────────────────┐   │
│ Should Continue? ├───┤ Yes (more pages)
└──────┬───────────┘   │
       │ No            │
       ▼               │
┌──────────────────┐   │
│ Aggregate Results│   │
└──────┬───────────┘   │
       │               │
       ▼               │
┌──────────────────┐   │
│    Finalize      │   │
└──────────────────┘   │
```

### 2. Service Layer Architecture

**TextractService**
- Handles all AWS Textract API interactions
- Implements retry logic with exponential backoff
- Supports both synchronous and asynchronous Textract jobs
- Parses Textract responses into structured format

**DatabricksLLMService**
- Manages Databricks Model Serving API calls
- Provides text enrichment, classification, and entity extraction
- Token usage estimation for cost tracking
- Template-based prompt engineering

**CostTracker**
- Real-time cost attribution per user and request
- Separate tracking for Textract and LLM costs
- Integration with Prometheus metrics

### 3. Database Schema

```
users
├── id (UUID, PK)
├── username
├── email
├── api_key
├── rate_limit_per_hour
└── timestamps

extraction_requests
├── id (UUID, PK)
├── user_id (FK → users)
├── correlation_id (for tracing)
├── status (pending/processing/completed/failed)
├── filename, file_type, file_size
├── temp_file_path, s3_bucket, s3_key
├── extracted_text
├── total_cost_usd
├── processing_time_seconds
└── timestamps

page_data
├── id (UUID, PK)
├── request_id (FK → extraction_requests)
├── page_number
├── raw_text (OCR output)
├── enriched_text (LLM output)
├── textract_response (JSON)
├── llm_response (JSON)
├── bounding_boxes, tables, forms (JSON)
├── ocr_confidence
└── processing times

cost_records
├── id (UUID, PK)
├── user_id (FK → users)
├── request_id (FK → extraction_requests)
├── service_type (textract/databricks_llm)
├── operation
├── units (pages or tokens)
├── cost_usd
└── timestamp

metrics
├── id (UUID, PK)
├── request_id (FK → extraction_requests)
├── metric_name
├── metric_value
├── metric_unit
└── tags (JSON)
```

### 4. API Layer Design

**FastAPI Endpoints:**
- `POST /api/v1/extract` - Submit extraction request
- `GET /api/v1/status/{request_id}` - Check status
- `GET /api/v1/result/{request_id}` - Get results
- `GET /api/v1/costs/{user_id}` - Cost summary
- `GET /api/v1/health` - Health check

**Design Principles:**
- Async/await throughout for non-blocking I/O
- Background task execution for long-running extractions
- Correlation IDs for request tracing
- Structured error responses

### 5. Observability Stack

**Logging:**
- Structured JSON logs in production
- Human-readable format in development
- Correlation IDs propagated through entire request lifecycle
- Context variables for thread-safe ID storage

**Metrics (Prometheus):**
- Request counters by status and user
- Latency histograms for OCR and LLM
- Cost tracking by service and user
- Error counters by type and service
- In-progress gauge for concurrency monitoring

**Distributed Tracing:**
- Correlation IDs in all logs and database records
- Request flow tracking across services
- Integration points for OpenTelemetry (future)

### 6. Security Architecture

**Authentication & Authorization:**
- Optional API key authentication
- Per-user rate limiting
- User-level cost attribution

**Data Protection:**
- No permanent document storage
- Automatic cleanup of temporary files
- Encrypted database connections
- HTTPS for all external communications

**AWS Security:**
- IAM roles for least-privilege access
- S3 bucket policies for temporary storage
- Textract API calls through secure AWS SDK

**Secrets Management:**
- Environment variables for local development
- AWS Secrets Manager for production
- No secrets in logs or error messages

### 7. Scalability Considerations

**Horizontal Scaling:**
- Stateless application servers
- Database connection pooling
- Async processing for I/O-bound operations

**Vertical Scaling:**
- Configurable concurrent page processing
- Memory-efficient streaming for large documents
- Batch processing support

**Performance Optimizations:**
- Page-level parallelization (up to `MAX_CONCURRENT_PAGES`)
- Lazy loading of page data
- Database indexing on frequently queried fields
- Connection pooling for AWS services

### 8. Error Handling Strategy

**Retry Logic:**
- Exponential backoff for transient failures
- Circuit breaker pattern for Textract/LLM services
- Maximum retry attempts configurable

**Error Recovery:**
- LangGraph checkpointing for workflow resumption
- Partial results saved even on failure
- Detailed error messages in database

**Graceful Degradation:**
- LLM enrichment optional (fallback to raw OCR)
- Continue processing remaining pages on single-page failure
- Status updates for long-running jobs

### 9. Deployment Architecture

**Container Strategy:**
- Multi-stage Docker build for minimal image size
- Health checks for orchestration
- Environment-based configuration

**Service Dependencies:**
- PostgreSQL for persistence
- AWS Textract for OCR
- Databricks for LLM inference
- Prometheus for metrics (optional)

**Deployment Patterns:**
- Docker Compose for single-node deployment
- Kubernetes-ready (future)
- Auto-scaling based on request queue depth

### 10. Extension Points

**Easy to Add:**
- New document formats (add parser in split_pages node)
- Additional LLM tasks (add methods to DatabricksLLMService)
- Custom enrichment pipelines (add nodes to LangGraph)
- New storage backends (implement repository pattern)
- Authentication providers (FastAPI dependency injection)

**Integration Points:**
- Webhook callbacks for completion events
- Message queue integration (RabbitMQ, SQS)
- Custom metrics exporters
- Alternative LLM providers

## Technology Choices Rationale

| Technology | Why Chosen | Alternatives Considered |
|------------|------------|-------------------------|
| **LangGraph** | State management, observability, extensibility | Airflow (too heavy), Temporal (complex), Prefect |
| **FastAPI** | Async support, auto-docs, performance | Flask (sync), Django (too heavy) |
| **PostgreSQL** | ACID compliance, JSON support, mature | MongoDB (no transactions), MySQL (weaker JSON) |
| **Amazon Textract** | Best-in-class OCR, table/form extraction | Google Cloud Vision (similar), Tesseract (quality) |
| **Databricks LLM** | Enterprise LLM serving, scalability | AWS Bedrock, Azure OpenAI (both supported) |
| **PyMuPDF** | Fast, accurate PDF rendering | PDFMiner (slower), PyPDF2 (less accurate) |

## Performance Characteristics

**Typical Latency:**
- Single page (OCR + LLM): ~8-10 seconds
- 10-page document: ~45-60 seconds
- 50-page document: ~3-4 minutes

**Throughput:**
- With 5 concurrent pages: ~30 pages/minute
- Scalable with more workers

**Cost Structure:**
- Textract: ~$0.0015 per page
- Databricks LLM: ~$0.008 per 1K tokens
- Typical document (10 pages): ~$0.10

## System Architecture

### High-Level Overview

[Client Applications]
        │
        ▼
┌─────────────────┐     ┌─────────────────┐
│                 │     │                 │
│  HTTP/API       ├────►│  FastAPI API    │
│  MCP Protocol   │     │                 │
└────────┬────────┘     └────────┬────────┘
         │                       │
         │                       │ Async Tasks
         │                       ▼
         │               ┌─────────────────┐
         │               │                 │
         └───────────────┤   Worker Pool   │
                         │                 │
                         └────────┬────────┘
                                  │
                                  ▼
                       ┌──────────────────────┐
                       │                      │
                       │  Extraction Workflow │
                       │                      │
                       └─────────┬───────────┘
                                 │
             ┌───────────────────┼───────────────────┐
             │                   │                   │
             ▼                   ▼                   ▼
  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
  │                 │  │                 │  │                 │
  │  Amazon Textract│  │  Databricks LLM  │  │   PostgreSQL    
  │    (OCR)        │  │   (Enrichment)   │  │    (Storage)    │
  │                 │  │                 │  │                 │
  └─────────────────┘  └─────────────────┘  └─────────────────┘
+----------------+                     +--------------------+
```


[Client Applications]
        │
        ▼
┌─────────────────┐     ┌─────────────────┐
│                 │     │                 │
│  HTTP/API       ├────►│  FastAPI API    │
│  MCP Protocol   │     │                 │
└────────┬────────┘     └────────┬────────┘
         │                       │
         │                       │ Async Tasks
         │                       ▼
         │               ┌─────────────────┐
         │               │                 │
         └───────────────┤   Worker Pool   │
                         │                 │
                         └────────┬────────┘
                                  │
                                  ▼
                       ┌──────────────────────┐
                       │                      │
                       │  Extraction Workflow │
                       │                      │
                       └─────────┬───────────┘
                                 │
             ┌───────────────────┼───────────────────┐
             │                   │                   │
             ▼                   ▼                   ▼
  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
  │                 │  │                 │  │                 │
  │  Amazon Textract│  │  Databricks LLM  │  │   PostgreSQL    │
  │    (OCR)        │  │   (Enrichment)   │  │    (Storage)    │
  │                 │  │                 │  │                 │
  └────────┬────────┘  └────────┬────────┘  └────────┬────────┘
           │                     │                    │
           │                     │                    │
           ▼                     ▼                    ▼
┌───────────────────────┐  ┌──────────────┐  ┌────────────────┐
│                       │  │              │  │                │
│  Prometheus Metrics   │  │  Logs       │  │  Metrics       │
│  - Request rates      │  │  - App logs  │  │  - Query perf  │
│  - Processing times   │  │  - Errors    │  │  - Connections │
│  - Error rates        │  │  - Warnings  │  │  - Locks       │
└───────────┬───────────┘  └──────┬───────┘  └────────┬───────┘
            │                      │                    
            └───────────┬──────────┘                    
                        │                               
                        ▼                               
                ┌─────────────────┐            
                │                 │                        
                │     Grafana     │
                │                 │            
                │  - Dashboards   │                     
                │  - Alerts       │           
                │  - Visualizations│
                └─────────────────┘



### Core Components

1. **API Layer (FastAPI)**
   - Handles HTTP requests and WebSocket connections
   - Manages authentication and authorization
   - Serves API documentation (Swagger/ReDoc)
   - Routes requests to appropriate handlers

2. **Document Processing**
   - **ExtractionWorkflow**: State machine for document processing
   - **TextractService**: Handles OCR via Amazon Textract
   - **LLM Service**: Provides text enrichment using Databricks LLM
   - **CostTracker**: Monitors and logs processing costs

3. **Persistence**
   - **PostgreSQL**: Primary data store
     - Extraction Requests
     - User Data
     - Cost Records
     - Page-level extraction data

4. **MCP Integration**
   - **MCP Server**: Implements the MCP 2.0 protocol
   - Provides standardized interface for document extraction
   - Supports multiple client types via stdio

5. **Monitoring & Observability**
   - **Prometheus**: Metrics collection
   - **Grafana**: Visualization and dashboards
   - Structured logging

### Data Flow

1. **Document Submission**:
   - Client uploads document via HTTP or MCP
   - API validates and stores request in DB
   - Background worker starts processing

2. **Document Processing**:
   - Extract pages using PyMuPDF
   - Process each page with Amazon Textract
   - Enrich text with Databricks LLM
   - Store results in database

3. **Result Retrieval**:
   - Clients poll for status/results
   - Results include extracted text and metadata
   - Cost information is tracked and available

## Future Enhancements

1. **Workflow Checkpointing**: Resume from failure points
2. **Distributed Processing**: Multi-worker support with message queue
3. **Caching Layer**: Redis for frequently accessed results
4. **Advanced Features**: OCR confidence thresholds, custom LLM prompts
5. **Monitoring**: Integration with Grafana/Datadog
6. **Multi-tenancy**: Organization-level isolation
7. **API Gateway**: Rate limiting, API versioning
8. **ML Pipeline**: Fine-tuned models for domain-specific extraction

