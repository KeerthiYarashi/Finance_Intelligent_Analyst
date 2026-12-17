import numpy as np
from typing import List, Dict, Any
import copy
import logging

logger = logging.getLogger(__name__)

class MMRSelector:
    """
    Maximal Marginal Relevance (MMR) Selector.
    Applies standard MMR logic after Cross-Encoder reranking.
    """
    
    def _sigmoid(self, x: float) -> float:
        """Deterministic sigmoid normalization to map logits to [0, 1]."""
        if x < -100:
            return 0.0
        return float(1.0 / (1.0 + np.exp(-x)))
        
    def _cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """Deterministic cosine similarity."""
        v1 = np.array(vec1, dtype=np.float64)
        v2 = np.array(vec2, dtype=np.float64)
        norm1 = np.linalg.norm(v1)
        norm2 = np.linalg.norm(v2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return float(np.dot(v1, v2) / (norm1 * norm2))

    def select(
        self,
        candidates: List[Dict[str, Any]],
        embeddings: Dict[str, List[float]],
        k: int,
        lambda_value: float
    ) -> List[Dict[str, Any]]:
        """
        Selects top_k candidates using Maximal Marginal Relevance (MMR).
        """
        if not (0.0 <= lambda_value <= 1.0):
            raise ValueError(f"Invalid lambda_value {lambda_value}. Must be in [0, 1]")
            
        if not candidates:
            return []

        # Attach embeddings to candidates for local processing
        processed_candidates = []
        max_rrf = max((c.get('rrf_score') or 0 for c in candidates), default=0) or 1.0
        for index, cand in enumerate(candidates):
            c = copy.deepcopy(cand)
            c["embedding"] = embeddings.get(c.get("chunk_id", ""), [])
            # Extract and normalize relevance
            if c.get('cross_encoder_score') is not None:
                c["mmr_relevance"] = self._sigmoid(c["cross_encoder_score"])
            elif c.get('evidence_selection_score') is not None:
                score = max(float(c['evidence_selection_score']), 0)
                c['mmr_relevance'] = score / (1 + score)
            elif c.get('rrf_score') is not None:
                c['mmr_relevance'] = max(float(c['rrf_score']), 0) / max_rrf
            else:
                c['mmr_relevance'] = 1.0 / (index + 1)
            processed_candidates.append(c)
            
        # Initial sort by mmr_relevance descending.
        # Tie-breaker: cross-encoder rank, then chunk_id. Ensures deterministic behavior.
        remaining = sorted(
            processed_candidates, 
            key=lambda c: (
                -c.get("mmr_relevance", 0.0),
                c.get("reranked_rank", 9999),
                c.get("chunk_id", "")
            )
        )
        
        selected = []
        
        # Determine actual k based on available candidates
        actual_k = min(k, len(remaining))
        
        while remaining and len(selected) < actual_k:
            best_score = -float('inf')
            best_idx = -1
            
            for i, cand in enumerate(remaining):
                rel = cand.get("mmr_relevance", 0.0)
                
                if not selected:
                    redundancy = 0.0
                else:
                    cand_emb = cand.get("embedding", [])
                    if not cand_emb:
                        redundancy = 0.0
                    else:
                        similarities = []
                        for sel in selected:
                            sel_emb = sel.get("embedding", [])
                            if not sel_emb:
                                similarities.append(0.0)
                            else:
                                similarities.append(self._cosine_similarity(cand_emb, sel_emb))
                        redundancy = max(similarities) if similarities else 0.0
                        
                mmr_score = lambda_value * rel - (1.0 - lambda_value) * redundancy
                
                # Deterministic tie-breaking: since `remaining` is already sorted deterministically,
                # we strictly use `>` so the earlier element wins ties.
                if mmr_score > best_score:
                    best_score = mmr_score
                    best_idx = i
                    cand["_current_redundancy"] = redundancy
                    cand["_current_mmr_score"] = mmr_score
                    
            if best_idx == -1:
                # Should not happen unless remaining is empty, but just in case
                best_idx = 0
                
            # Pop best candidate
            best_cand = remaining.pop(best_idx)
            
            # Record scores
            best_cand["mmr_score"] = best_cand.get("_current_mmr_score", 0.0)
            best_cand["mmr_relevance_component"] = best_cand.get("mmr_relevance", 0.0)
            best_cand["mmr_redundancy_component"] = best_cand.get("_current_redundancy", 0.0)
            
            # Cleanup temp keys
            best_cand.pop("_current_redundancy", None)
            best_cand.pop("_current_mmr_score", None)
            best_cand["selection_method"] = "mmr"
            best_cand["mmr_rank"] = len(selected) + 1
            # Explicitly preserve cross_encoder_rank to not lose it if downstream overrides "rank"
            best_cand["cross_encoder_rank"] = best_cand.get("reranked_rank") 
            best_cand["rank"] = len(selected) + 1 # Update rank for ContextBuilder compatibility
            
            selected.append(best_cand)
            
        for sel in selected:
            sel.pop("embedding", None)
            
        return selected
