CREATE TABLE IF NOT EXISTS semantic_cache (
    cache_id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL,
    company_id TEXT NOT NULL,
    cache_version TEXT NOT NULL,
    query_text TEXT NOT NULL,
    query_embedding vector(384) NOT NULL,
    normalized_query TEXT,
    answer TEXT NOT NULL,
    sources JSONB,
    validation JSONB,
    calculation JSONB,
    analysis JSONB,
    self_correction JSONB,
    targeted_retry JSONB,
    abstention JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMP WITH TIME ZONE
);

CREATE INDEX IF NOT EXISTS idx_semantic_cache_workspace_company ON semantic_cache(workspace_id, company_id);
CREATE INDEX IF NOT EXISTS idx_semantic_cache_embedding ON semantic_cache USING hnsw (query_embedding vector_cosine_ops);
