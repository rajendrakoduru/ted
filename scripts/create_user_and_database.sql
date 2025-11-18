-- =====================================================
-- Create PostgreSQL user/role and database for TED
-- Run this as a superuser (e.g., postgres)
-- =====================================================

-- Create user 'ted' with password
CREATE USER ted WITH PASSWORD 'ted';

-- Grant CREATEDB privilege to allow creating databases
ALTER ROLE ted WITH CREATEDB;

-- Set default search_path for the 'ted' role
ALTER ROLE ted SET search_path = ted, public;

-- Create database 'ted' owned by user 'ted'
CREATE DATABASE ted
  WITH OWNER = ted
  ENCODING = 'UTF8'
  TEMPLATE = template0;

-- Grant connect privilege
GRANT CONNECT ON DATABASE ted TO ted;