from typing import List, Dict, Any

class RRF:
    """
    Reciprocal Rank Fusion implementation.
    RRF(d) = Σ 1 / (k + rank(d))
    """
    def __init__(self, k: int = 60):
        self.k = k
        
    def fuse(
        self,
        dense_results: List[Dict[str, Any]],
        bm25_results: List[Dict[str, Any]],
        top_k: int = 10,
        target_periods: List[str] = None,
        weights: Dict[str, float] = None
    ) -> List[Dict[str, Any]]:
        """
        Fuses dense and bm25 results based on rank positions,
        with fiscal-period and source provenance weighting.
        """
        w = {
            "period_match": 1.25,
            "conflicting_period": 0.85,
            "table": 1.15,
            "press_release": 1.10,
            "slide": 0.95
        }
        if weights:
            w.update(weights)

        fused_scores = {}
        chunk_map = {}
        
        # Process Dense Results
        for rank, res in enumerate(dense_results, 1):
            c_id = res["chunk_id"]
            if c_id not in chunk_map:
                chunk_map[c_id] = res.copy()
            
            chunk_map[c_id]["dense_rank"] = rank
            chunk_map[c_id]["dense_score"] = res.get("similarity", res.get("distance", 0.0))
            fused_scores[c_id] = fused_scores.get(c_id, 0.0) + (1.0 / (self.k + rank))
            
        # Process BM25 Results
        for rank, res in enumerate(bm25_results, 1):
            c_id = res["chunk_id"]
            if c_id not in chunk_map:
                chunk_map[c_id] = res.copy()
                
            chunk_map[c_id]["bm25_rank"] = rank
            fused_scores[c_id] = fused_scores.get(c_id, 0.0) + (1.0 / (self.k + rank))
            
        # Apply fiscal-period and source provenance alignment
        for c_id, base_score in list(fused_scores.items()):
            chunk = chunk_map[c_id]
            doc_id = (chunk.get("document_id") or "").lower()
            content = (chunk.get("content") or "").lower()
            chunk_type = (chunk.get("chunk_type") or "").lower()
            metadata = chunk.get("metadata") or {}
            if not isinstance(metadata, dict):
                metadata = {}
            source_name = " ".join(
                str(metadata.get(key) or "")
                for key in ("doc_type", "document_type", "source_file")
            ).lower()
            source_name = " ".join(
                part for part in (
                    source_name,
                    str(chunk.get("doc_type") or ""),
                    str(chunk.get("document_type") or ""),
                    str(chunk.get("source_file") or ""),
                    str(chunk.get("document") or ""),
                    doc_id,
                )
                if part
            ).lower()
            
            weight = 1.0
            if target_periods:
                has_period_match = False
                for p in target_periods:
                    p_clean = p.lower().replace(" ", "")
                    p_under = p.lower().replace(" ", "_")
                    if p_clean in doc_id.replace("_", "") or p_under in doc_id or p.lower() in content:
                        has_period_match = True
                        break
                
                if has_period_match:
                    weight *= w["period_match"]
                else:
                    # Deprioritize chunks clearly belonging to an unrequested quarter
                    has_other_quarter = any(
                        f"q{q}" in doc_id
                        for q in [1, 2, 3, 4]
                        if not any(f"q{q}" in p.lower() for p in target_periods)
                    )
                    if has_other_quarter:
                        weight *= w["conflicting_period"]

            # Primary financial source priority: tables and earnings statements
            if (
                chunk_type == "table"
                or "primary_financial_table" in source_name
                or "financial_table" in source_name
                or "audited_table" in source_name
            ):
                weight *= w["table"]
            elif (
                "earnings" in source_name
                or "press_release" in source_name
                or "pressrelease" in source_name
                or "annual_report" in source_name
            ):
                weight *= w["press_release"]
            elif (
                "investor" in source_name
                or "slide_presentation" in source_name
                or "slides" in source_name
            ):
                weight *= w["slide"]

            fused_scores[c_id] = base_score * weight

        # Sort by RRF score descending
        sorted_chunks = sorted(fused_scores.items(), key=lambda x: x[1], reverse=True)
        
        final_results = []
        for rrf_rank, (c_id, rrf_score) in enumerate(sorted_chunks[:top_k], 1):
            chunk = chunk_map[c_id]
            chunk["rrf_score"] = rrf_score
            chunk["rank"] = rrf_rank
            
            if "dense_rank" not in chunk:
                chunk["dense_rank"] = None
            if "bm25_rank" not in chunk:
                chunk["bm25_rank"] = None
                
            final_results.append(chunk)
            
        return final_results
