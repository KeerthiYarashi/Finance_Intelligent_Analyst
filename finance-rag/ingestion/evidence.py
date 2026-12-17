from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
import uuid

class Evidence(BaseModel):
    evidence_id: str = Field(default_factory=lambda: f"ev_{uuid.uuid4().hex[:8]}")
    company_id: str
    workspace_id: str
    document_id: str
    page_id: str
    source_file: str
    source_type: str = "pdf"
    page: Optional[int] = None
    slide_number: Optional[int] = None
    section: Optional[str] = None
    element_type: str  # e.g., 'text', 'table', 'figure', 'heading', 'image'
    content: str
    structured_data: Dict[str, Any] = Field(default_factory=dict)
    caption: Optional[str] = None
    
    parent_evidence_id: Optional[str] = None
    previous_evidence_id: Optional[str] = None
    next_evidence_id: Optional[str] = None
    
    image_path: Optional[str] = None
    source_bbox: Dict[str, Any] = Field(default_factory=dict)
    provenance: Dict[str, Any] = Field(default_factory=dict)

    def to_dict(self):
        return self.model_dump()
