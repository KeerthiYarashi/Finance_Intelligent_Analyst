
-- finance-rag/storage/schema_phase19.sql

CREATE TABLE IF NOT EXISTS company_memory (
    memory_id VARCHAR(128) PRIMARY KEY,
    workspace_id VARCHAR(128) NOT NULL,
    company_id VARCHAR(128) NOT NULL,
    
    memory_type VARCHAR(64) NOT NULL, -- FACT, METRIC, PERIOD_VALUE, TREND, COMPARISON_REFERENCE
    
    metric VARCHAR(128),
    entity VARCHAR(128),
    
    period VARCHAR(64),
    period_type VARCHAR(64),
    
    value VARCHAR(255),
    normalized_value DOUBLE PRECISION,
    unit VARCHAR(64),
    currency VARCHAR(16),
    
    source_evidence_ids JSONB,
    source_document_ids JSONB,
    source_hashes JSONB,
    
    confidence DOUBLE PRECISION,
    
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    
    valid_from TIMESTAMP WITH TIME ZONE,
    valid_to TIMESTAMP WITH TIME ZONE,
    
    metadata JSONB
);

-- Indexes for relevant lookups
CREATE INDEX IF NOT EXISTS idx_company_memory_workspace_company 
ON company_memory (workspace_id, company_id);

CREATE INDEX IF NOT EXISTS idx_company_memory_metric 
ON company_memory (workspace_id, company_id, metric);

CREATE INDEX IF NOT EXISTS idx_company_memory_period 
ON company_memory (workspace_id, company_id, period);

-- Identity hash for deduplication
CREATE UNIQUE INDEX IF NOT EXISTS idx_company_memory_dedup
ON company_memory (workspace_id, company_id, metric, period, COALESCE(entity, ''));
