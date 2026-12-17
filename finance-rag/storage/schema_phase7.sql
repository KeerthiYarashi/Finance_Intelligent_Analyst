-- Phase 7: Retrieval Chunks + pgvector Schema

-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Create retrieval_chunks table
CREATE TABLE IF NOT EXISTS retrieval_chunks (
    chunk_id          TEXT PRIMARY KEY,
    document_id       TEXT NOT NULL REFERENCES documents(document_id) ON DELETE CASCADE,
    workspace_id      TEXT NOT NULL,
    company_id        TEXT NOT NULL,
    content           TEXT NOT NULL,
    evidence_ids      JSONB NOT NULL DEFAULT '[]'::jsonb,
    section           TEXT,
    page_start        INTEGER,
    page_end          INTEGER,
    chunk_type        TEXT NOT NULL,
    previous_chunk_id TEXT REFERENCES retrieval_chunks(chunk_id) ON DELETE SET NULL DEFERRABLE INITIALLY DEFERRED,
    next_chunk_id     TEXT REFERENCES retrieval_chunks(chunk_id) ON DELETE SET NULL DEFERRABLE INITIALLY DEFERRED,
    metadata          JSONB NOT NULL DEFAULT '{}'::jsonb,
    embedding         vector(384),
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes for efficient queries
CREATE INDEX IF NOT EXISTS idx_retrieval_chunks_document_id ON retrieval_chunks(document_id);
CREATE INDEX IF NOT EXISTS idx_retrieval_chunks_company_id ON retrieval_chunks(company_id);
CREATE INDEX IF NOT EXISTS idx_retrieval_chunks_workspace_id ON retrieval_chunks(workspace_id);

-- HNSW Index for cosine distance retrieval
-- Requires pgvector 0.5.0+ and building index AFTER some data is there, or can be built empty.
-- m=16, ef_construction=64 are common defaults
CREATE INDEX IF NOT EXISTS idx_retrieval_chunks_embedding 
ON retrieval_chunks USING hnsw (embedding vector_cosine_ops);
