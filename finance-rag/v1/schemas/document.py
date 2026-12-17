from pydantic import BaseModel
from typing import Optional

class DocumentUploadResponse(BaseModel):
    document_id: str
    workspace_id: str
    company_id: str
    status: str
    filename: str
    evidence_count: int = 0
    chunks_count: int = 0
    is_duplicate: Optional[bool] = False
    message: Optional[str] = None

class DocumentStatusResponse(BaseModel):
    document_id: str
    workspace_id: str
    company_id: str
    status: str
    error_message: Optional[str] = None
