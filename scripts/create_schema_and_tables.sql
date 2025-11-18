-- Create schema owned by role 'ted'
CREATE SCHEMA IF NOT EXISTS ted AUTHORIZATION ted;

-- Optional: set search path for this session
SET search_path = ted, public;

-- ====== Table: users ======
CREATE TABLE IF NOT EXISTS ted.users (
  id UUID PRIMARY KEY,
  username VARCHAR(100) NOT NULL,
  email VARCHAR(255),
  api_key VARCHAR(255),
  is_active BOOLEAN DEFAULT TRUE,
  rate_limit_per_hour INTEGER DEFAULT 100,
  created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT NOW(),
  updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT NOW()
);

-- Constraints
ALTER TABLE ted.users
  ADD CONSTRAINT uq_users_username UNIQUE (username) DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE ted.users
  ADD CONSTRAINT uq_users_email UNIQUE (email) DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE ted.users
  ADD CONSTRAINT uq_users_api_key UNIQUE (api_key) DEFERRABLE INITIALLY IMMEDIATE;

-- Indexes
CREATE INDEX IF NOT EXISTS ix_users_username ON ted.users (username);


-- ====== Table: extraction_requests ======
CREATE TABLE IF NOT EXISTS ted.extraction_requests (
  id UUID PRIMARY KEY,
  user_id UUID NOT NULL,
  correlation_id VARCHAR(100) NOT NULL,
  status VARCHAR(50) DEFAULT 'pending',

  filename VARCHAR(500) NOT NULL,
  file_type VARCHAR(50) NOT NULL,
  file_size INTEGER NOT NULL,
  total_pages INTEGER,

  temp_file_path VARCHAR(1000),
  s3_bucket VARCHAR(255),
  s3_key VARCHAR(1000),

  extracted_text TEXT,
  metadata JSONB,  -- mapped in code as request_metadata -> column "metadata"

  processing_time_seconds DOUBLE PRECISION,
  total_cost_usd DOUBLE PRECISION,
  error_message TEXT,

  created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT NOW(),
  started_at TIMESTAMP WITHOUT TIME ZONE,
  completed_at TIMESTAMP WITHOUT TIME ZONE,

  CONSTRAINT fk_extraction_requests_user
    FOREIGN KEY (user_id) REFERENCES ted.users (id)
    ON DELETE CASCADE,

  CONSTRAINT uq_extraction_requests_correlation_id UNIQUE (correlation_id)
);

-- Indexes
CREATE INDEX IF NOT EXISTS ix_extraction_requests_user_id ON ted.extraction_requests (user_id);
CREATE INDEX IF NOT EXISTS ix_extraction_requests_correlation_id ON ted.extraction_requests (correlation_id);


-- ====== Table: page_data ======
CREATE TABLE IF NOT EXISTS ted.page_data (
  id UUID PRIMARY KEY,
  request_id UUID NOT NULL,
  page_number INTEGER NOT NULL,

  raw_text TEXT,
  textract_response JSONB,
  ocr_confidence DOUBLE PRECISION,

  enriched_text TEXT,
  llm_response JSONB,

  bounding_boxes JSONB,
  tables JSONB,
  forms JSONB,

  ocr_time_seconds DOUBLE PRECISION,
  llm_time_seconds DOUBLE PRECISION,

  created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT NOW(),

  CONSTRAINT fk_page_data_request
    FOREIGN KEY (request_id) REFERENCES ted.extraction_requests (id)
    ON DELETE CASCADE
);

-- Indexes
CREATE INDEX IF NOT EXISTS ix_page_data_request_id ON ted.page_data (request_id);
CREATE INDEX IF NOT EXISTS ix_page_data_request_page ON ted.page_data (request_id, page_number);


-- ====== Table: cost_records ======
CREATE TABLE IF NOT EXISTS ted.cost_records (
  id UUID PRIMARY KEY,
  user_id UUID NOT NULL,
  request_id UUID NOT NULL,

  service_type VARCHAR(50) NOT NULL,  -- 'textract' or 'databricks_llm'
  operation VARCHAR(100) NOT NULL,
  units DOUBLE PRECISION NOT NULL,     -- pages or tokens
  cost_usd DOUBLE PRECISION NOT NULL,

  metadata JSONB,                      -- mapped in code as cost_metadata -> column "metadata"
  created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT NOW(),

  CONSTRAINT fk_cost_records_user
    FOREIGN KEY (user_id) REFERENCES ted.users (id)
    ON DELETE CASCADE,

  CONSTRAINT fk_cost_records_request
    FOREIGN KEY (request_id) REFERENCES ted.extraction_requests (id)
    ON DELETE CASCADE
);

-- Indexes
CREATE INDEX IF NOT EXISTS ix_cost_records_user_id ON ted.cost_records (user_id);
CREATE INDEX IF NOT EXISTS ix_cost_records_request_id ON ted.cost_records (request_id);


-- ====== Table: metrics ======
CREATE TABLE IF NOT EXISTS ted.metrics (
  id UUID PRIMARY KEY,
  request_id UUID NOT NULL,

  metric_name VARCHAR(100) NOT NULL,
  metric_value DOUBLE PRECISION NOT NULL,
  metric_unit VARCHAR(50) NOT NULL,

  tags JSONB,
  created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT NOW(),

  CONSTRAINT fk_metrics_request
    FOREIGN KEY (request_id) REFERENCES ted.extraction_requests (id)
    ON DELETE CASCADE
);

-- Indexes
CREATE INDEX IF NOT EXISTS ix_metrics_request_id ON ted.metrics (request_id);
CREATE INDEX IF NOT EXISTS ix_metrics_metric_name ON ted.metrics (metric_name);


-- Optional: ensure role 'ted' owns objects (if created by superuser)
ALTER SCHEMA ted OWNER TO ted;
ALTER TABLE ted.users OWNER TO ted;
ALTER TABLE ted.extraction_requests OWNER TO ted;
ALTER TABLE ted.page_data OWNER TO ted;
ALTER TABLE ted.cost_records OWNER TO ted;
ALTER TABLE ted.metrics OWNER TO ted;

-- Optional: reasonable privileges for 'ted'
GRANT USAGE ON SCHEMA ted TO ted;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA ted TO ted;
GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA ted TO ted;