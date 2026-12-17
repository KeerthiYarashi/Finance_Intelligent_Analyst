from typing import List, Dict, Any, Optional
import time

from storage.postgres import PostgresStorage
from embeddings.embedder import Embedder
from retrieval.bm25_retriever import BM25Retriever
from retrieval.rrf import RRF

class HybridRetriever:
    """
    Coordinates Dense (PGVector) and Lexical (BM25) retrieval using RRF.
    """
    def __init__(self, db: PostgresStorage, embedder: Embedder, rrf_k: int = 60):
        self.db = db
        self.embedder = embedder
        self.bm25 = BM25Retriever(db)
        self.rrf = RRF(k=rrf_k)
        
    def retrieve(
        self,
        query: str,
        workspace_id: str,
        company_id: str,
        dense_top_k: int = 20,
        bm25_top_k: int = 20,
        rrf_top_k: int = 10,
        document_ids: Optional[List[str]] = None,
        target_periods: Optional[List[str]] = None,
        weights: Optional[Dict[str, float]] = None
    ) -> Dict[str, Any]:
        """
        Retrieves hybrid candidates. Returns candidates and metadata (including latencies).
        """
        import re
        if target_periods is None:
            # Auto-extract periods from query if not explicitly passed
            extracted = re.findall(
                r'(?:FY\s*\d{2,4}\s*Q[1-4]|Q[1-4]\s*FY\s*\d{2,4}|FY\s*\d{2,4})',
                query.upper()
            )
            target_periods = [re.sub(r'\s+', ' ', p.strip()) for p in extracted]

        # 1. Dense Retrieval
        t0 = time.time()
        query_embedding = self.embedder.embed_texts([query])[0]
        dense_results = self.db.search_chunks(
            workspace_id=workspace_id,
            company_id=company_id,
            query_embedding=query_embedding,
            limit=dense_top_k,
            document_ids=document_ids
        )
        t_dense = time.time() - t0
        
        # 2. BM25 Lexical Retrieval
        t0 = time.time()
        bm25_results = self.bm25.retrieve(
            query=query,
            workspace_id=workspace_id,
            company_id=company_id,
            top_k=bm25_top_k,
            document_ids=document_ids
        )
        t_bm25 = time.time() - t0
        
        # 3. RRF Fusion with Period Alignment & Weights
        t0 = time.time()
        final_results = self.rrf.fuse(
            dense_results,
            bm25_results,
            top_k=rrf_top_k,
            target_periods=target_periods,
            weights=weights
        )
        t_rrf = time.time() - t0
        
        return {
            "results": final_results,
            "latency": {
                "dense": t_dense,
                "bm25": t_bm25,
                "rrf": t_rrf,
                "total": t_dense + t_bm25 + t_rrf
            },
            "counts": {
                "dense_candidates": len(dense_results),
                "bm25_candidates": len(bm25_results),
                "fused_total": len(final_results)
            }
        }
