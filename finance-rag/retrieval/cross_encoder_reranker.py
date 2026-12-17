import logging
import torch
from typing import List, Dict, Any
from sentence_transformers import CrossEncoder

logger = logging.getLogger(__name__)

class CrossEncoderReranker:
    """
    Reranks candidate chunks using a Sentence-Transformers Cross-Encoder.
    Input: (query, candidate_chunk_text)
    Output: Reranked candidates with Cross-Encoder scores.
    """
    def __init__(self, model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2", batch_size: int = 16):
        self.model_name = model_name
        self.batch_size = batch_size
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        
        logger.info(f"Loading CrossEncoder '{model_name}' on device '{self.device}'...")
        try:
            self.model = CrossEncoder(self.model_name, device=self.device)
            logger.info("CrossEncoder loaded successfully.")
        except Exception as e:
            logger.error(f"Failed to load CrossEncoder '{model_name}': {str(e)}")
            self.model = None

    def rerank(self, query: str, candidates: List[Dict[str, Any]], top_k: int = 10) -> List[Dict[str, Any]]:
        """
        Reranks a list of candidate chunks against the query.
        """
        if not candidates:
            return []
            
        if len(candidates) == 1:
            # Single candidate, just return it as rank 1
            candidates[0]["reranked_rank"] = 1
            candidates[0]["cross_encoder_score"] = 0.0
            return candidates
            
        if not self.model:
            logger.warning("CrossEncoder model is not loaded. Returning original candidates.")
            return candidates[:top_k]

        # Prepare pairs: (query, chunk_content)
        pairs = [[query, chunk.get("content", "")] for chunk in candidates]
        
        try:
            # Batch prediction
            scores = self.model.predict(pairs, batch_size=self.batch_size)
            
            # Attach scores
            for idx, chunk in enumerate(candidates):
                chunk["cross_encoder_score"] = float(scores[idx])
                
            # Sort by Cross-Encoder score descending, then by RRF rank ascending, then by chunk_id
            # This handles ties deterministically
            reranked = sorted(
                candidates,
                key=lambda c: (
                    -c.get("cross_encoder_score", -9999.0),
                    c.get("rank", 9999), 
                    c.get("chunk_id", "")
                )
            )
            
            # Assign final reranked rank
            final_results = []
            for rank, chunk in enumerate(reranked[:top_k], 1):
                chunk["rrf_rank"] = chunk.get("rank")
                chunk["reranked_rank"] = rank
                # Preserve rank key for context builder compatibility
                chunk["rank"] = rank 
                final_results.append(chunk)
                
            return final_results
            
        except Exception as e:
            logger.error(f"CrossEncoder inference failed: {str(e)}")
            # Graceful fallback: return original candidates
            return candidates[:top_k]
