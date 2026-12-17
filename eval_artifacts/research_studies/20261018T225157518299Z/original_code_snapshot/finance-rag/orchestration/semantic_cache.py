import json
import uuid
import logging
import re
import copy
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from orchestration.fiscal_periods import extract_fiscal_periods

logger = logging.getLogger(__name__)

# Configurable defaults
CACHE_SIMILARITY_THRESHOLD = 0.94
CACHE_TTL_SECONDS = 86400 * 7  # 7 days
CACHE_VERSION = "v6_verified_financial_claims"


def request_signature(query):
    """Conservative reuse: equivalent words/period notation, never similarity alone."""
    text = str(query or '').lower()
    pattern = r'fy[\s_-]*(?:\d{4}|\d{2})(?:[\s_-]*q[1-4])?|q[1-4][\s_-]*fy[\s_-]*(?:\d{4}|\d{2})'
    text = re.sub(pattern, lambda m: ' ' + ' '.join(sorted(extract_fiscal_periods(m.group()))) + ' ', text, flags=re.I)
    text = text.replace("’", "'")
    text = re.sub(r"\b(\w+)'s\b", r'\1', text)
    stopwords = {'what', 'was', 'is', 'the', 'a', 'an', 'in', 'for', 'of', 'please', 'tell', 'me'}
    return tuple(sorted(w for w in re.findall(r'[a-z]+\d*[a-z0-9]*|[-+]?\d+(?:\.\d+)?|[%$€£]', text.lower()) if w not in stopwords))


def is_refusal(answer):
    return bool(re.search(r"insufficient (?:evidence|data|information)|evidence is insufficient|not possible to (?:provide|compare|determine)|not (?:enough|available|provided|explicitly stated)|does not contain|cannot (?:answer|determine|provide)|can't provide|unable to determine", str(answer or ''), re.I))


def answer_periods_match(query, answer):
    requested = {p for p in extract_fiscal_periods(query) if 'Q' in p}
    answered = {p for p in extract_fiscal_periods(answer) if 'Q' in p}
    return not requested or not answered or requested.issubset(answered)


def context_dependent(query):
    return bool(re.search(r'\b(this|that|these|those|above|it|them|its|latest|today)\b|most recent|current quarter|last reported', str(query or ''), re.I))

class SemanticCache:
    """
    Phase 17 — Semantic Cache
    
    Evidence-aware, validation-aware semantic cache.
    Reuses previously validated results for similar queries, isolated by workspace and company.
    """
    def __init__(
        self,
        db,
        embedder,
        similarity_threshold: float = CACHE_SIMILARITY_THRESHOLD,
        ttl_seconds: int = CACHE_TTL_SECONDS,
        cache_version: str = CACHE_VERSION
    ):
        self.db = db
        self.embedder = embedder
        self.similarity_threshold = similarity_threshold
        self.ttl_seconds = ttl_seconds
        self.cache_version = cache_version

    def lookup(
        self,
        workspace_id: str,
        company_id: str,
        query: str,
        analysis: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Look up a query in the semantic cache.
        Returns a dict with 'hit': True/False and 'response': ... if hit.
        """
        # We need the query embedding to search the cache
        if context_dependent(query):
            return {'hit': False}
        try:
            query_embedding = self.embedder.embed_texts([query])[0]
            results = self.db.search_semantic_cache(
            workspace_id=workspace_id,
            company_id=company_id,
            query_embedding=query_embedding,
            cache_version=self.cache_version,
            limit=5
            )
        except Exception:
            logger.warning('Cache lookup unavailable; using normal retrieval', exc_info=True)
            return {'hit': False}
        
        for res in results:
            res = copy.deepcopy(res)
            for field in ('sources', 'validation', 'analysis', 'abstention'):
                if isinstance(res.get(field), str):
                    try:
                        res[field] = json.loads(res[field])
                    except (ValueError, TypeError):
                        res[field] = None
            if not res.get('query_text') or request_signature(query) != request_signature(res['query_text']):
                continue
            if not self._meets_admission_policy(res):
                continue
            if not answer_periods_match(query, res.get('answer')):
                continue
            if not self._sources_current(workspace_id, company_id, res['sources']):
                continue
            if analysis and set(extract_fiscal_periods(query)) != set(extract_fiscal_periods(res['query_text'])):
                continue
            similarity = res.get("similarity", 0)
            if similarity >= self.similarity_threshold:
                # Potential hit. Check numerical safety constraints.
                # If the query is numerical, require stronger similarity or matching analysis.
                # In this phase, we do a simple check.
                if analysis and analysis.get("query_type") == "NUMERICAL":
                    # For numerical queries, if we have normalized query elements, they should match.
                    # As a proxy, require a higher similarity threshold for numerical queries.
                    if similarity < max(self.similarity_threshold + 0.03, 0.97):
                        logger.info(f"Cache miss (numerical safety): Similarity {similarity} < 0.97")
                        continue
                
                # Valid hit!
                response = self._build_hit_response(res, similarity)
                response['query'] = query
                return {"hit": True, "response": response}
                
        return {"hit": False}

    def _sources_current(self, workspace_id, company_id, sources):
        ids = sorted({eid for source in sources for eid in source.get('evidence_ids', [])})
        try:
            fresh = self.db.get_chunks_by_evidence_ids(workspace_id, company_id, ids)
            by_id = {chunk['chunk_id']: chunk for chunk in fresh}
            for source in sources:
                chunk = by_id.get(source.get('chunk_id'))
                if not chunk or not source.get('content') or source['content'] != chunk.get('content'):
                    return False
                if not set(source.get('evidence_ids', [])).issubset(set(chunk.get('evidence_ids', []))):
                    return False
            return True
        except Exception:
            logger.warning('Cannot verify cached sources; using normal retrieval', exc_info=True)
            return False

    def _build_hit_response(self, cache_record: Dict[str, Any], similarity: float) -> Dict[str, Any]:
        """
        Reconstructs the standard orchestrator response from a cache record.
        """
        # Parse JSON fields
        for field in ["sources", "validation", "calculation", "analysis", "self_correction", "targeted_retry", "abstention"]:
            if isinstance(cache_record.get(field), str):
                try:
                    cache_record[field] = json.loads(cache_record[field])
                except json.JSONDecodeError:
                    pass
        
        response = {
            "answer": cache_record.get("answer"),
            "abstained": False,  # We only cache non-abstained PASS results
            "sources": cache_record.get("sources", []),
            "query": cache_record.get("query_text"),
            "retrieved_chunks": len(cache_record.get("sources", [])),
            "analysis": cache_record.get("analysis", {}),
            "validation": cache_record.get("validation", {"status": "PASS"}),
            "cache": {
                "hit": True,
                "cache_id": cache_record.get("cache_id"),
                "similarity": similarity
            }
        }
        
        if cache_record.get("calculation"):
            response["calculation"] = cache_record["calculation"]
        if cache_record.get("self_correction"):
            response["self_correction"] = cache_record["self_correction"]
        if cache_record.get("targeted_retry"):
            response["targeted_retry"] = cache_record["targeted_retry"]
        if cache_record.get("abstention"):
            response["abstention"] = cache_record["abstention"]
        
        return response

    def maybe_store(
        self,
        workspace_id: str,
        company_id: str,
        query: str,
        result: Dict[str, Any]
    ) -> bool:
        """
        Evaluates a final result and stores it in the cache if it meets admission criteria.
        Returns True if stored, False otherwise.
        """
        if context_dependent(query) or not self._meets_admission_policy(result) or not answer_periods_match(query, result.get('answer')):
            return False

        # Need the embedding again (in a real system, we'd pass it down, but re-embedding is cheap enough)
        try:
            query_embedding = self.embedder.embed_texts([query])[0]
        except Exception:
            logger.warning('Cache embedding unavailable; answer will not be cached', exc_info=True)
            return False
        
        cache_id = f"cache_{uuid.uuid4().hex[:12]}"
        
        # Calculate expiration
        expires_at = None
        if self.ttl_seconds:
            expires_at = datetime.utcnow() + timedelta(seconds=self.ttl_seconds)
            
        entry = {
            "cache_id": cache_id,
            "workspace_id": workspace_id,
            "company_id": company_id,
            "cache_version": self.cache_version,
            "query_text": query,
            "query_embedding": query_embedding,
            "normalized_query": json.dumps(result.get("analysis", {})),
            "answer": result.get("answer", ""),
            "sources": result.get("sources"),
            "validation": result.get("validation"),
            "calculation": result.get("calculation"),
            "analysis": result.get("analysis"),
            "self_correction": result.get("self_correction"),
            "targeted_retry": result.get("targeted_retry"),
            "abstention": result.get("abstention"),
            "expires_at": expires_at
        }
        
        try:
            return self.db.insert_cache_entry(entry)
        except Exception as e:
            logger.error(f"Failed to insert cache entry: {e}")
            return False
            
    def _meets_admission_policy(self, result: Dict[str, Any]) -> bool:
        """
        Only cache if:
        - final validation status == PASS
        - abstained == False
        - answer exists
        - sources exist
        """
        abstention = result.get('abstention') or {}
        if not isinstance(abstention, dict) or result.get("abstained", False) or abstention.get('abstained'):
            return False
            
        val = result.get("validation") or {}
        if not isinstance(val, dict) or val.get("status") != "PASS":
            return False
            
        if not result.get("answer") or is_refusal(result.get('answer')):
            return False
            
        sources = result.get('sources')
        if not isinstance(sources, list) or not sources or not all(isinstance(s, dict) for s in sources):
            return False

        if not any(s.get('evidence_ids') for s in result['sources'] if isinstance(s, dict)):
            return False
            
        return True
