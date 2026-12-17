-- Phase 22: Visual Evidence Schema

CREATE TABLE IF NOT EXISTS visual_evidence (
    visual_evidence_id TEXT PRIMARY KEY,
    evidence_id TEXT NOT NULL REFERENCES evidence(evidence_id) ON DELETE CASCADE,
    document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE CASCADE,
    workspace_id TEXT NOT NULL,
    company_id TEXT NOT NULL,
    figure_type TEXT,
    title TEXT,
    x_axis TEXT,
    y_axis TEXT,
    units TEXT,
    observations JSONB NOT NULL DEFAULT '[]'::jsonb,
    numeric_values JSONB NOT NULL DEFAULT '[]'::jsonb,
    uncertainties JSONB NOT NULL DEFAULT '[]'::jsonb,
    raw_vlm_output TEXT,
    model TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_visual_evidence_evidence_id ON visual_evidence(evidence_id);
CREATE INDEX IF NOT EXISTS idx_visual_evidence_document_id ON visual_evidence(document_id);
CREATE INDEX IF NOT EXISTS idx_visual_evidence_workspace_id ON visual_evidence(workspace_id);
CREATE INDEX IF NOT EXISTS idx_visual_evidence_company_id ON visual_evidence(company_id);
