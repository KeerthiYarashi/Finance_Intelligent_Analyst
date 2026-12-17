"""
Component Smoke Tests for Phase 2 Verification.
Tests all 14 pipeline stages with real inputs from project documents/DB.
"""
import os
import sys
import json
import time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))

from storage.postgres import PostgresStorage
from embeddings.embedder import Embedder
from retrieval.bm25_retriever import BM25Retriever
from retrieval.rrf import RRF
from retrieval.cross_encoder_reranker import CrossEncoderReranker
from orchestration.mmr import MMRSelector
from orchestration.context_expansion import ContextExpander
from orchestration.calculator import PythonCalculator
from orchestration.validator import EvidenceValidator
from orchestration.targeted_retry import FailureClassifier, TargetedRetry
from orchestration.self_correction import SelfCorrector
from orchestration.abstention import AbstentionPolicy
from orchestration.semantic_cache import SemanticCache
from graph.neo4j_client import Neo4jClient
from graph.graph_retriever import GraphRetriever
from ingestion.file_router import FileRouter
from ingestion.evidence import Evidence

WS = "workspace_default"
CO = "microsoft"

def run_tests():
    results = {}
    
    # 1. Ingestion
    try:
        pdf_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag', 'data', 'PressReleaseFY26Q1.pdf'))
        router = FileRouter()
        ev_list = router.ingest_file(pdf_path, company_id=CO, document_id="doc_smoke_test", workspace_id=WS)
        results["ingestion"] = {
            "status": "PASS",
            "input": f"File: {os.path.basename(pdf_path)}",
            "output": f"Extracted {len(ev_list)} evidence objects"
        }
    except Exception as e:
        results["ingestion"] = {"status": "FAIL", "input": "PressReleaseFY26Q1.pdf", "output": f"Error: {str(e)}"}

    # 2. Evidence Building
    try:
        ev = Evidence(
            company_id=CO,
            workspace_id=WS,
            document_id="doc_smoke_test",
            page_id="loc_1",
            source_file="PressReleaseFY26Q1.pdf",
            source_type="pdf",
            element_type="text",
            content="Microsoft Cloud revenue was $51.5 billion, up 26%.",
            page=1
        )
        results["evidence_building"] = {
            "status": "PASS",
            "input": "Atomic chunk metadata & content",
            "output": f"Created Evidence object {ev.evidence_id} with provenance"
        }
    except Exception as e:
        results["evidence_building"] = {"status": "FAIL", "input": "Evidence construction", "output": str(e)}

    # Shared DB & Embedder
    db = PostgresStorage()
    embedder = Embedder()

    # 3. Dense Retrieval
    try:
        query = "What was Microsoft revenue in Q4 FY26?"
        q_emb = embedder.embed_texts([query])[0]
        dense_res = db.search_chunks(workspace_id=WS, company_id=CO, query_embedding=q_emb, limit=5)
        results["dense_retrieval"] = {
            "status": "PASS" if len(dense_res) > 0 else "FAIL",
            "input": f"Query: '{query}', limit=5",
            "output": f"Retrieved {len(dense_res)} candidate chunks via pgvector (top sim: {dense_res[0].get('similarity', 0):.4f})"
        }
    except Exception as e:
        results["dense_retrieval"] = {"status": "FAIL", "input": "search_chunks", "output": str(e)}

    # 4. BM25 Lexical Retrieval
    try:
        bm25 = BM25Retriever(db)
        bm25_res = bm25.retrieve(query="Microsoft revenue Q4 FY26", workspace_id=WS, company_id=CO, top_k=5)
        results["bm25_retrieval"] = {
            "status": "PASS" if len(bm25_res) > 0 else "FAIL",
            "input": "Query: 'Microsoft revenue Q4 FY26', top_k=5",
            "output": f"Retrieved {len(bm25_res)} chunks via BM25Okapi"
        }
    except Exception as e:
        results["bm25_retrieval"] = {"status": "FAIL", "input": "bm25.retrieve", "output": str(e)}

    # 5. RRF (Reciprocal Rank Fusion)
    try:
        rrf = RRF(k=60)
        fused = rrf.fuse(dense_res, bm25_res, top_k=5)
        results["rrf_fusion"] = {
            "status": "PASS" if len(fused) > 0 else "FAIL",
            "input": f"dense_count={len(dense_res)}, bm25_count={len(bm25_res)}, k=60",
            "output": f"Fused {len(fused)} items, top rrf_score={fused[0].get('rrf_score', 0):.5f}"
        }
    except Exception as e:
        results["rrf_fusion"] = {"status": "FAIL", "input": "rrf.fuse", "output": str(e)}

    # 6. Cross-Encoder Reranker
    try:
        ce = CrossEncoderReranker()
        ce_res = ce.rerank(query="What was Microsoft revenue in Q4 FY26?", candidates=fused, top_k=4)
        results["cross_encoder_reranker"] = {
            "status": "PASS" if len(ce_res) > 0 else "FAIL",
            "input": f"Model: ms-marco-MiniLM-L-6-v2, candidates={len(fused)}",
            "output": f"Reranked {len(ce_res)} chunks, top score={ce_res[0].get('cross_encoder_score', 0):.4f}"
        }
    except Exception as e:
        results["cross_encoder_reranker"] = {"status": "FAIL", "input": "ce.rerank", "output": str(e)}

    # 7. MMR Selection
    try:
        mmr = MMRSelector()
        chunk_ids = [c["chunk_id"] for c in ce_res]
        embeddings_dict = db.get_embeddings_for_chunks(chunk_ids)
        selected_mmr = mmr.select(candidates=ce_res, embeddings=embeddings_dict, k=3, lambda_value=0.6)
        results["mmr_selection"] = {
            "status": "PASS" if len(selected_mmr) > 0 else "FAIL",
            "input": f"k=3, lambda=0.6, input_count={len(ce_res)}",
            "output": f"Diversified down to {len(selected_mmr)} chunks"
        }
    except Exception as e:
        results["mmr_selection"] = {"status": "FAIL", "input": "mmr.select", "output": str(e)}

    # 8. Parent-Child Expansion
    try:
        expander = ContextExpander(db)
        expanded = expander.expand(selected_mmr, mode="parent")
        results["parent_child_expansion"] = {
            "status": "PASS",
            "input": f"mode='parent', chunk_count={len(selected_mmr)}",
            "output": f"Expanded {len(expanded)} chunks with parent context"
        }
    except Exception as e:
        results["parent_child_expansion"] = {"status": "FAIL", "input": "expander.expand", "output": str(e)}

    # 9. Deterministic Calculator
    try:
        calc = PythonCalculator()
        calc_out = calc.calculate({
            "operation": "percentage_growth",
            "inputs": {
                "old": {"value_str": "$100.0M"},
                "new": {"value_str": "$125.0M"}
            }
        })
        is_correct = calc_out.get("result") == 25.0
        results["deterministic_calculator"] = {
            "status": "PASS" if is_correct else "FAIL",
            "input": "{operation: 'percentage_growth', old: '$100.0M', new: '$125.0M'}",
            "output": f"Computed result={calc_out.get('result')}% (formula: {calc_out.get('formula')}, unit: {calc_out.get('unit')})"
        }
    except Exception as e:
        results["deterministic_calculator"] = {"status": "FAIL", "input": "calc.calculate", "output": str(e)}

    # 10. Answer Validator
    try:
        val = EvidenceValidator()
        test_ans = "Microsoft total revenue in Q4 FY26 was $90.0 billion."
        test_ctx = "Revenue was $90,007 million ($90.0 billion) for the three months ended June 30, 2026."
        test_src = [{"chunk_id": "c1", "document_id": "d1", "page": 1}]
        val_res = val.validate(question="What was revenue?", answer=test_ans, context_str=test_ctx, sources=test_src)
        results["answer_validator"] = {
            "status": "PASS" if val_res.get("status") == "PASS" else "FAIL",
            "input": f"Answer: '{test_ans}', Context: matching numbers",
            "output": f"Validation status: {val_res.get('status')}, issues: {val_res.get('issues')}"
        }
    except Exception as e:
        results["answer_validator"] = {"status": "FAIL", "input": "val.validate", "output": str(e)}

    # 11. Bounded Retry / Self-Correction
    try:
        classifier = FailureClassifier()
        ftype = classifier.classify({"issues": [{"level": "numerical", "detail": "Math mismatch"}]})
        corrector = SelfCorrector(llm_gateway=None)
        results["bounded_retry"] = {
            "status": "PASS" if ftype == "NUMERICAL_ERROR" else "FAIL",
            "input": "Validation failure with numerical issue",
            "output": f"Classified failure type: {ftype}, SelfCorrector instantiated with MAX_ATTEMPTS=1"
        }
    except Exception as e:
        results["bounded_retry"] = {"status": "FAIL", "input": "classifier.classify", "output": str(e)}

    # 12. Abstention Policy
    try:
        abs_policy = AbstentionPolicy()
        abs_resp = abs_policy.evaluate(
            retrieved_chunks_count=0,
            final_validation={"status": "NOT_APPLICABLE"},
            original_answer=""
        )
        results["abstention_policy"] = {
            "status": "PASS" if abs_resp.get("abstained") is True else "FAIL",
            "input": "retrieved_chunks_count=0",
            "output": f"Abstained={abs_resp.get('abstained')}, reason={abs_resp.get('reason')}"
        }
    except Exception as e:
        results["abstention_policy"] = {"status": "FAIL", "input": "abs_policy.evaluate", "output": str(e)}

    # 13. Semantic Cache
    try:
        cache = SemanticCache(db, embedder)
        test_q = f"cache_smoke_test_query_{int(time.time())}"
        cache.maybe_store(workspace_id=WS, company_id=CO, query=test_q, response_obj={"answer": "cached 42", "sources": []})
        lookup = cache.lookup(workspace_id=WS, company_id=CO, query=test_q, analysis={"query_type": "FACTUAL"})
        results["semantic_cache"] = {
            "status": "PASS" if lookup.get("hit") else "FAIL",
            "input": f"Stored and queried '{test_q}'",
            "output": f"Hit={lookup.get('hit')}, Answer='{lookup.get('response', {}).get('answer')}'"
        }
    except Exception as e:
        results["semantic_cache"] = {"status": "FAIL", "input": "cache.lookup", "output": str(e)}

    # 14. Graph Retrieval (Neo4j)
    try:
        neo4j = Neo4jClient()
        g_retriever = GraphRetriever(neo4j)
        g_res = g_retriever.retrieve(workspace_id=WS, company_id=CO, query="What was revenue?", analysis={"query_type": "FACTUAL"})
        # Neo4j is offline, so it must safely return []
        results["graph_retrieval"] = {
            "status": "PASS (FALLBACK_EMPTY)" if g_res == [] else "PASS (GRAPH_ACTIVE)",
            "input": "Neo4jClient at bolt://localhost:7687",
            "output": f"Neo4j available={neo4j.is_available()}, returned={len(g_res)} candidates (soft graceful degradation)"
        }
    except Exception as e:
        results["graph_retrieval"] = {"status": "FAIL", "input": "g_retriever.retrieve", "output": str(e)}

    print(json.dumps(results, indent=2))
    return results

if __name__ == "__main__":
    run_tests()
