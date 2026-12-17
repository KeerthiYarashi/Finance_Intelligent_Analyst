import re
import logging
from typing import List, Dict, Any, Optional
from rank_bm25 import BM25Okapi
from storage.postgres import PostgresStorage

logger = logging.getLogger(__name__)

class BM25Retriever:
    """
    BM25 Lexical Retriever mapping to PGVector chunks.
    Maintains an in-memory index built dynamically from PostgreSQL.
    """
    def __init__(self, db: PostgresStorage):
        self.db = db
        # cache: (workspace_id, company_id) -> {"bm25": BM25Okapi, "chunks": List[Dict], "chunk_ids": set}
        self.indices = {}

    def tokenize(self, text: str) -> List[str]:
        """
        Deterministic, fast, financial-term friendly tokenization.
        Keeps words, numbers, and tokens with hyphens/dollars/percentages (e.g., $100, fy-2025, 50%).
        """
        text = text.lower()
        return re.findall(r'\$?[a-z0-9]+(?:-[a-z0-9]+)*%?', text)

    def _sync_index(self, workspace_id: str, company_id: str, document_ids: Optional[List[str]] = None):
        """
        Incrementally builds or updates the BM25 index from PostgreSQL authoritative chunks.
        """
        doc_key = tuple(sorted(document_ids)) if document_ids else None
        key = (workspace_id, company_id, doc_key)
        if key not in self.indices:
            self.indices[key] = {"bm25": None, "chunks": [], "chunk_ids": set()}
            
        cache = self.indices[key]
        
        # Fetch authoritative chunks from DB
        all_db_chunks = self.db.get_all_chunks(workspace_id, company_id, document_ids=document_ids)
        
        new_chunks_added = False
        for chunk in all_db_chunks:
            c_id = chunk["chunk_id"]
            content = (chunk.get("content") or "").strip()
            if not content:
                continue
            if c_id not in cache["chunk_ids"]:
                cache["chunk_ids"].add(c_id)
                cache["chunks"].append(chunk)
                new_chunks_added = True
                
        # Rebuild BM25 if new chunks were added
        if new_chunks_added and cache["chunks"]:
            tokenized_corpus = [self.tokenize(c["content"]) for c in cache["chunks"]]
            cache["bm25"] = BM25Okapi(tokenized_corpus)
            logger.debug(f"Rebuilt BM25 index for {key}. Total chunks: {len(cache['chunks'])}")

    def retrieve(self, query: str, workspace_id: str, company_id: str, top_k: int = 10, document_ids: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        Retrieves top_k chunks using BM25.
        """
        self._sync_index(workspace_id, company_id, document_ids=document_ids)
        
        doc_key = tuple(sorted(document_ids)) if document_ids else None
        key = (workspace_id, company_id, doc_key)
        cache = self.indices[key]
        
        if not cache["bm25"] or not cache["chunks"]:
            return []
            
        tokenized_query = self.tokenize(query)
        scores = cache["bm25"].get_scores(tokenized_query)
        
        # Get top-k indices
        top_n = min(top_k, len(scores))
        top_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_n]
        
        results = []
        for rank, idx in enumerate(top_indices, 1):
            score = scores[idx]
            if score > 0:
                chunk = cache["chunks"][idx].copy()
                chunk["bm25_score"] = float(score)
                chunk["bm25_rank"] = rank
                results.append(chunk)
                
        return results
