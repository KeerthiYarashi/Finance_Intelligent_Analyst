-- Phase 6: Supabase PostgreSQL + Evidence Storage Schema

-- Create documents table
CREATE TABLE IF NOT EXISTS documents (
    document_id    TEXT PRIMARY KEY,
    workspace_id   TEXT NOT NULL,
    company_id     TEXT NOT NULL,
    source_file    TEXT NOT NULL,
    source_type    TEXT NOT NULL,
    source_hash    TEXT,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    metadata       JSONB NOT NULL DEFAULT '{}'::jsonb
);

-- Create evidence table
CREATE TABLE IF NOT EXISTS evidence (
    evidence_id           TEXT PRIMARY KEY,
    document_id           TEXT NOT NULL REFERENCES documents(document_id) ON DELETE CASCADE,
    workspace_id          TEXT NOT NULL,
    company_id            TEXT NOT NULL,
    page_id               TEXT NOT NULL,
    source_file           TEXT NOT NULL,
    source_type           TEXT NOT NULL,
    page                  INTEGER,
    slide_number          INTEGER,
    section               TEXT,
    element_type          TEXT NOT NULL,
    content               TEXT,
    structured_data       JSONB NOT NULL DEFAULT '{}'::jsonb,
    caption               TEXT,
    parent_evidence_id    TEXT REFERENCES evidence(evidence_id) ON DELETE SET NULL,
    previous_evidence_id  TEXT,
    next_evidence_id      TEXT,
    image_path            TEXT,
    source_bbox           JSONB,
    provenance            JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes for efficient queries
CREATE INDEX IF NOT EXISTS idx_documents_company_id ON documents(company_id);
CREATE INDEX IF NOT EXISTS idx_documents_workspace_id ON documents(workspace_id);

CREATE INDEX IF NOT EXISTS idx_evidence_document_id ON evidence(document_id);
CREATE INDEX IF NOT EXISTS idx_evidence_page_id ON evidence(page_id);
CREATE INDEX IF NOT EXISTS idx_evidence_element_type ON evidence(element_type);
CREATE INDEX IF NOT EXISTS idx_evidence_company_id ON evidence(company_id);
CREATE INDEX IF NOT EXISTS idx_evidence_workspace_id ON evidence(workspace_id);
