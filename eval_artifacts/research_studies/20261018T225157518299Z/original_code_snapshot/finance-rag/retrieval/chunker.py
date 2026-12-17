import hashlib
from typing import List, Dict, Any

class StructureAwareChunker:
    """
    Groups Evidence Objects into Retrieval Chunks based on structure.
    Preserves tables, figures, and groups headings with their following text.
    """
    def __init__(self, version: str = "v1", max_chunk_chars: int = 1500):
        self.version = version
        self.max_chunk_chars = max_chunk_chars

    def _generate_chunk_id(self, document_id: str, evidence_ids: List[str]) -> str:
        """Deterministic chunk identity."""
        base_string = f"{document_id}_{'_'.join(evidence_ids)}_{self.version}"
        return f"chk_{hashlib.sha256(base_string.encode('utf-8')).hexdigest()[:16]}"

    def process_document(self, document_id: str, evidence_objects: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Processes a list of chronologically/logically ordered evidence objects
        for a single document.
        """
        chunks = []
        current_chunk_evidence = []
        current_content_length = 0
        current_section = None
        current_chunk_type = "text"
        
        # Helper to build a chunk from current accumulated evidence
        def finalize_chunk():
            nonlocal current_chunk_evidence, current_content_length, current_section, current_chunk_type
            if not current_chunk_evidence:
                return
            
            # Build content
            content_parts = []
            workspace_id = current_chunk_evidence[0]["workspace_id"]
            company_id = current_chunk_evidence[0]["company_id"]
            evidence_ids = []
            page_start = float('inf')
            page_end = 0
            
            for ev in current_chunk_evidence:
                evidence_ids.append(ev["evidence_id"])
                
                # Format content nicely
                text = ev.get("content", "")
                if not text and ev.get("structured_data"):
                    # Fallback for structured tables without raw content string
                    text = str(ev["structured_data"])
                
                if ev["element_type"] == "heading":
                    content_parts.append(f"# {text}")
                elif ev["element_type"] == "table":
                    caption = ev.get("caption") or ""
                    cap_str = f"Table Caption: {caption}\n" if caption else ""
                    content_parts.append(f"{cap_str}{text}")
                elif ev["element_type"] == "figure":
                    caption = ev.get("caption") or ""
                    cap_str = f"Figure Caption: {caption}\n" if caption else ""
                    content_parts.append(f"{cap_str}{text}")
                else:
                    content_parts.append(text)
                
                # Pages
                p = ev.get("page")
                if p is not None:
                    if p < page_start: page_start = p
                    if p > page_end: page_end = p
            
            if page_start == float('inf'):
                page_start = None
                page_end = None
                
            chunk_content = "\n\n".join(content_parts)
            
            # Metadata
            chunk = {
                "chunk_id": self._generate_chunk_id(document_id, evidence_ids),
                "document_id": document_id,
                "workspace_id": workspace_id,
                "company_id": company_id,
                "content": chunk_content,
                "evidence_ids": evidence_ids,
                "section": current_section,
                "page_start": page_start,
                "page_end": page_end,
                "chunk_type": current_chunk_type,
                "metadata": {"version": self.version}
            }
            chunks.append(chunk)
            
            # Reset
            current_chunk_evidence = []
            current_content_length = 0
            current_section = None
            current_chunk_type = "text"

        for ev in evidence_objects:
            # Table or Figure should usually be their own chunks or bound tightly
            el_type = ev["element_type"]
            text_len = len(ev.get("content") or "")
            
            # If section changes, flush (unless it's the very first item)
            if current_chunk_evidence and ev.get("section") != current_section:
                finalize_chunk()

            # If it's a table or figure, we probably want it as a standalone chunk
            # Flush whatever we had before
            if el_type in ["table", "figure"]:
                if current_chunk_evidence:
                    finalize_chunk()
                current_chunk_evidence.append(ev)
                current_section = ev.get("section")
                current_chunk_type = el_type
                finalize_chunk()
                continue
                
            # It's a text/heading element
            if current_content_length + text_len > self.max_chunk_chars and current_chunk_evidence:
                # Only flush if we already have something and it's not a heading we're trying to attach to
                last_ev = current_chunk_evidence[-1]
                if last_ev["element_type"] != "heading":
                    finalize_chunk()
            
            current_chunk_evidence.append(ev)
            current_content_length += text_len
            current_section = ev.get("section")
            current_chunk_type = "text"
            
        # Flush remaining
        finalize_chunk()
        
        # Link previous and next chunks
        for i in range(len(chunks)):
            chunks[i]["previous_chunk_id"] = chunks[i-1]["chunk_id"] if i > 0 else None
            chunks[i]["next_chunk_id"] = chunks[i+1]["chunk_id"] if i < len(chunks) - 1 else None
            
        return chunks
