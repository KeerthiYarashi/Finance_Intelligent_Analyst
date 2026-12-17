import os
import mimetypes
from pathlib import Path
from typing import List, Optional

from .evidence import Evidence
from .parser import FinancialDocumentParser

class UnsupportedFormatError(Exception):
    """Raised when the uploaded file type is not supported."""
    pass

class FileRouter:
    """
    Acts as the ingestion boundary for the Finance Intelligent Analyst.
    Identifies file types and routes them to the unified document parser.
    """
    
    SUPPORTED_EXTENSIONS = {
        ".pdf": "pdf",
        ".docx": "docx",
        ".pptx": "pptx",
        ".jpg": "jpg",
        ".jpeg": "jpeg",
        ".png": "png",
        ".webp": "webp"
    }

    def __init__(self):
        self.parser = FinancialDocumentParser()

    def identify_format(self, file_path: str) -> str:
        """
        Determines the source type based on extension and basic MIME validation.
        """
        path = Path(file_path)
        ext = path.suffix.lower()
        
        if ext not in self.SUPPORTED_EXTENSIONS:
            raise UnsupportedFormatError(f"File extension '{ext}' is not supported. Supported extensions: {list(self.SUPPORTED_EXTENSIONS.keys())}")
            
        # Optional: verify MIME type is broadly what we expect
        mime_type, _ = mimetypes.guess_type(file_path)
        if not mime_type:
            # Fallback to extension if MIME can't be guessed
            return self.SUPPORTED_EXTENSIONS[ext]
            
        return self.SUPPORTED_EXTENSIONS[ext]

    def ingest_file(
        self, 
        file_path: str, 
        company_id: str, 
        document_id: str,
        workspace_id: str = "workspace_default"
    ) -> List[Evidence]:
        """
        Ingests a file, determining its format and routing it to the parser.
        Returns a unified List of Evidence objects.
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")
            
        # 1. Identify Format
        source_type = self.identify_format(file_path)
        
        # 2. Route to Parser
        # Since Docling natively handles PDF, DOCX, PPTX, and Images with the exact same
        # DocumentConverter interface, we can pass it directly to our unified parser.
        # If we later need separate libraries for different formats, the branching happens here.
        evidence_objects = self.parser.parse_document(
            file_path=file_path,
            company_id=company_id,
            document_id=document_id,
            workspace_id=workspace_id,
            source_type=source_type
        )
        
        return evidence_objects
