-- Phase 18: Short-Term Conversation Memory

CREATE TABLE IF NOT EXISTS conversations (
    conversation_id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL,
    company_id TEXT NOT NULL,
    state JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS conversation_turns (
    turn_id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL REFERENCES conversations(conversation_id),
    turn_number INTEGER NOT NULL,
    user_query TEXT NOT NULL,
    resolved_query TEXT,
    resolution_status TEXT,
    resolution_metadata JSONB,
    assistant_answer TEXT,
    source_evidence_ids JSONB,
    calculation JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_conversation_turns_conv ON conversation_turns(conversation_id, turn_number);
CREATE INDEX IF NOT EXISTS idx_conversations_workspace ON conversations(workspace_id, company_id);
