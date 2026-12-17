from typing import List, Dict, Any

class ContextBuilder:
    """
    Context Builder for formatting retrieved chunks into an LLM-friendly prompt.
    Preserves ranking, handles duplicates, and retains source metadata.
    """
    
    @staticmethod
    def unique_chunks(retrieved_chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Preserve distinct tables sharing headers; deduplicate full source identity."""
        seen_chunks = set()
        seen_content_signatures = set()
        unique_chunks = []
        for chunk in retrieved_chunks:
            cid = chunk.get("chunk_id")
            content = chunk.get("content", "").strip()
            content_sig = (chunk.get('document_id'), chunk.get('page_start'),
                           ' '.join(content.split()))
            if (not cid or cid not in seen_chunks) and content_sig not in seen_content_signatures:
                unique_chunks.append(chunk)
                seen_chunks.add(cid)
                if content_sig:
                    seen_content_signatures.add(content_sig)
        return unique_chunks

    def build_context(self, retrieved_chunks: List[Dict[str, Any]]) -> str:
        if not retrieved_chunks:
            return ""
        unique_chunks = self.unique_chunks(retrieved_chunks)
        # Format the context
        context_parts = []
        for i, chunk in enumerate(unique_chunks, 1):
            doc_id = chunk.get("document_id", "Unknown")
            page = chunk.get("page_start", "Unknown")
            section = chunk.get("section", "Unknown")
            content = chunk.get("content", "").strip()
            evidence_ids_str = ", ".join(chunk.get("evidence_ids", []))
            
            # Determine if this was directly retrieved or added as context
            expansion_type = chunk.get("expansion_type", "retrieved")
            sources_list = chunk.get("expansion_sources", [expansion_type])
            source_desc = "Directly Retrieved" if expansion_type == "retrieved" else f"Added as Context ({', '.join(sources_list)})"
            
            chunk_type = chunk.get("chunk_type", "text")
            doc_lower = str(doc_id).lower()
            if chunk_type == "table":
                doc_nature = "Primary Financial Table"
            elif "earnings" in doc_lower or "pressrelease" in doc_lower or "annual_report" in doc_lower:
                doc_nature = "Audited Report / Press Release"
            elif "investor" in doc_lower or "slides" in doc_lower:
                doc_nature = "Investor Presentation Slide"
            else:
                doc_nature = "Financial Document"

            # Format block
            block = (
                f"SOURCE {i} [{source_desc} | Type: {doc_nature}]\n"
                f"Evidence IDs: {evidence_ids_str}\n"
                f"Document: {doc_id}\n"
                f"Page: {page}\n"
                f"Section: {section}\n"
                f"Content:\n{content}\n"
            )
            context_parts.append(block)
            
        return "\n".join(context_parts)
