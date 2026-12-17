from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional, Literal

class SourceCitation(BaseModel):
    evidence_id: str
    document_id: str
    source_filename: str
    page: Optional[int] = None
    section: Optional[str] = None
    evidence_type: str
    excerpt: Optional[str] = None
    rank: Optional[int] = None

class ChatRequest(BaseModel):
    workspace_id: str
    company_id: str
    conversation_id: Optional[str] = None
    message: str
    generation_mode: Optional[Literal['rag', 'cag', 'auto']] = None

class ChatResponse(BaseModel):
    answer: str
    conversation_id: Optional[str] = None
    message_id: Optional[str] = None
    status: str = "success"
    abstained: bool = False
    abstention_reason: Optional[str] = None
    validation_status: Optional[str] = None
    sources: List[SourceCitation] = Field(default_factory=list)
    calculations: Optional[Dict[str, Any]] = None
    latency_ms: Optional[float] = None
    cag: Optional[Dict[str, Any]] = None
    workflow: Optional[Dict[str, Any]] = None
    usage: Optional[Dict[str, Any]] = None
