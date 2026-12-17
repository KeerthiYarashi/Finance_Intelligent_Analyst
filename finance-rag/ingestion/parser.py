import json
import uuid
import traceback
from pathlib import Path
from typing import List, Dict, Any, Optional

from docling.document_converter import DocumentConverter
from docling.datamodel.document import DoclingDocument
from docling.datamodel.base_models import DocumentStream

from .evidence import Evidence

class FinancialDocumentParser:
    def __init__(self):
        self.converter = DocumentConverter()

    def parse_document(
        self, 
        file_path: str, 
        company_id: str, 
        document_id: str, 
        workspace_id: str = "workspace_default",
        source_type: str = "pdf"
    ) -> List[Evidence]:
        """Parses a document into structured Evidence objects."""
        evidence_list = []
        path = Path(file_path)
        
        try:
            # 1. Parse with Docling
            conv_result = self.converter.convert(str(path))
            doc: DoclingDocument = conv_result.document
            
            # 2. Iterate through document elements in reading order
            for item, level in doc.iterate_items():
                
                element_type = type(item).__name__.lower()
                content = ""
                structured_data = {}
                bbox = {}
                page_num = None
                
                # Default mapping of docling classes to our element types
                mapped_type = "text"
                
                if "text" in element_type or "paragraph" in element_type or "listitem" in element_type:
                    content = item.text if hasattr(item, 'text') else ""
                    mapped_type = "text"
                elif "section" in element_type or "heading" in element_type or "title" in element_type:
                    content = item.text if hasattr(item, 'text') else ""
                    mapped_type = "heading"
                elif "table" in element_type:
                    content = item.export_to_markdown() if hasattr(item, 'export_to_markdown') else ""
                    mapped_type = "table"
                elif "picture" in element_type or "image" in element_type or "figure" in element_type:
                    mapped_type = "figure"
                else:
                    # Generic fallback
                    if hasattr(item, "text"):
                        content = item.text
                
                # Get bounding box and page if available
                if item.prov and len(item.prov) > 0:
                    prov = item.prov[0]
                    page_num = prov.page_no
                    if prov.bbox:
                        bbox = {
                            "l": prov.bbox.l,
                            "t": prov.bbox.t,
                            "r": prov.bbox.r,
                            "b": prov.bbox.b
                        }

                # Construct Evidence arguments dynamically based on source type
                evidence_kwargs = {
                    "company_id": company_id,
                    "workspace_id": workspace_id,
                    "document_id": document_id,
                    "page_id": f"{document_id}_loc{page_num if page_num else 'unknown'}",
                    "source_file": path.name,
                    "source_type": source_type,
                    "element_type": mapped_type,
                    "content": content,
                    "structured_data": structured_data,
                    "source_bbox": bbox,
                    "provenance": {
                        "docling_type": element_type
                    }
                }
                
                if source_type == "pdf":
                    evidence_kwargs["page"] = page_num
                elif source_type == "pptx":
                    evidence_kwargs["slide_number"] = page_num
                elif source_type in ("jpg", "jpeg", "png", "webp"):
                    evidence_kwargs["page"] = None # Images don't have pages
                elif source_type == "docx":
                    evidence_kwargs["page"] = None # DOCX uses logical structure, not physical pages
                
                # Create the Evidence object
                evidence = Evidence(**evidence_kwargs)
                evidence_list.append(evidence)
                
        except Exception as e:
            print(f"Error parsing {file_path}: {e}")
            traceback.print_exc()
            raise e
            
        return evidence_list

    def extract_dataset(self, manifest_path: str, base_dir: str) -> Dict[str, Any]:
        """Parses all documents in the manifest and returns statistics."""
        with open(manifest_path, 'r') as f:
            manifest = json.load(f)
            
        results = {
            "documents_attempted": 0,
            "documents_successfully_parsed": 0,
            "documents_failed": 0,
            "pages_processed": 0,
            "text_elements": 0,
            "tables": 0,
            "figures": 0,
            "total_evidence_objects": 0,
            "errors": []
        }
        
        all_evidence = []
        
        for item in manifest:
            results["documents_attempted"] += 1
            rel_path = item.get("relative_path", "").replace("\\\\", "/")
            full_path = Path(base_dir) / rel_path
            
            try:
                evidence_list = self.parse_document(
                    file_path=str(full_path),
                    company_id=item["company_id"],
                    document_id=item["document_id"]
                )
                all_evidence.extend(evidence_list)
                results["documents_successfully_parsed"] += 1
                
                # Update stats
                for ev in evidence_list:
                    results["total_evidence_objects"] += 1
                    if ev.page > results["pages_processed"]:
                        results["pages_processed"] = ev.page
                    if ev.element_type in ("text", "heading"):
                        results["text_elements"] += 1
                    elif ev.element_type == "table":
                        results["tables"] += 1
                    elif ev.element_type == "figure":
                        results["figures"] += 1
                        
            except Exception as e:
                results["documents_failed"] += 1
                results["errors"].append({
                    "document": item["filename"],
                    "error": str(e)
                })
                
        return results, all_evidence
