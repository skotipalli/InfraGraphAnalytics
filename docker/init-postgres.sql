-- InfraGraphAnalytics PostgreSQL Initialization Script
-- This script runs automatically when the PostgreSQL container starts

-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Grant all privileges to the application user
GRANT ALL PRIVILEGES ON DATABASE infragraph TO infragraph;

-- Log successful initialization
DO $$
BEGIN
    RAISE NOTICE 'InfraGraphAnalytics database initialized successfully';
    RAISE NOTICE 'Extensions enabled: vector, uuid-ossp';
END $$;
