export interface SourceCitation {
  evidence_id: string;
  document_id: string;
  source_filename: string;
  page?: number | null;
  section?: string | null;
  evidence_type: string;
  excerpt?: string | null;
  rank?: number | null;
}

export interface ChatRequest {
  workspace_id: string;
  company_id: string;
  conversation_id?: string | null;
  message: string;
}

export interface ChatResponse {
  cached?: boolean;
  answer: string;
  conversation_id?: string | null;
  message_id?: string | null;
  status: string;
  abstained: boolean;
  abstention_reason?: string | null;
  validation_status?: string | null;
  sources: SourceCitation[];
  calculations?: Record<string, any> | null;
  latency_ms?: number | null;
}

export interface DocumentUploadResponse {
  document_id: string;
  workspace_id: string;
  company_id: string;
  status: string;
  filename: string;
  evidence_count: number;
  chunks_count: number;
  is_duplicate?: boolean;
  message?: string;
}
