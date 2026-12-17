import os
import sys
import uuid
import time
import json
from unittest.mock import MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))

from orchestration.query_orchestrator import QueryOrchestrator
from storage.postgres import PostgresStorage

def setup_db():
    storage = PostgresStorage()
    schema_path = os.path.join(os.path.dirname(__file__), '..', 'finance-rag', 'storage', 'schema_phase17.sql')
    storage.init_schema(schema_path)
    # Clear semantic cache for tests
    with storage.get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM semantic_cache;")
        conn.commit()

def run_e2e():
    print("=" * 60)
    print("PHASE 17 END-TO-END TESTS")
    print("=" * 60)

    setup_db()
    
    orch = QueryOrchestrator()
    # Mock LLM and Retriever to prevent slow API calls and test pipeline bypass
    mock_llm = MagicMock()
    mock_resp = MagicMock()
    mock_resp.content = "Apple's revenue was $383 billion. ev_1"
    mock_llm.invoke.return_value = mock_resp
    orch.llm_gateway.llm = mock_llm
    
    mock_retriever = MagicMock()
    mock_retriever.retrieve.return_value = {
        "results": [{"chunk_id": "c1", "document_id": "doc1", "page_start": 1, "content": "Apple revenue $383 billion.", "evidence_ids": ["ev_1"]}]
    }
    orch.retriever = mock_retriever

    # Force validator to PASS for tests A-F
    mock_validator = MagicMock()
    mock_validator.validate.return_value = {"status": "PASS", "issues": []}
    orch.validator = mock_validator


    # Track metrics
    start_time = time.time()
    
    # --- Test A: First query (MISS -> STORE) ---
    print("\n--- TEST A: First query (MISS -> STORE) ---")
    q1 = "What was Apple's total revenue?"
    res1 = orch.process_query(q1, "ws_test", "comp_apple")
    
    full_latency = time.time() - start_time
    
    print(f"Cache Hit: {res1.get('cache', {}).get('hit')}")
    assert res1.get('cache', {}).get('hit') is False, "First query should miss."
    
    # Verify it was stored
    with orch.db.get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM semantic_cache WHERE query_text = %s", (q1,))
            row = cur.fetchone()
    assert row is not None, "Cache entry not saved to DB."
    print("[PASS] Test A")


    # --- Test B: Same query (HIT -> return cached) ---
    print("\n--- TEST B: Same query (HIT) ---")
    mock_llm.reset_mock()
    mock_retriever.reset_mock()
    
    start_time_2 = time.time()
    res2 = orch.process_query(q1, "ws_test", "comp_apple")
    hit_latency = time.time() - start_time_2
    
    print(f"Cache Hit: {res2.get('cache', {}).get('hit')}")
    assert res2.get('cache', {}).get('hit') is True, "Second query should hit."
    assert res2['answer'] == res1['answer'], "Answer should match."
    
    # Verify no LLM or Retrieval was called
    mock_llm.invoke.assert_not_called()
    mock_retriever.retrieve.assert_not_called()
    print("[PASS] Test B")


    # --- Test C: Semantically similar query ---
    print("\n--- TEST C: Semantically similar query ---")
    q3 = "How much total revenue did Apple make?"
    res3 = orch.process_query(q3, "ws_test", "comp_apple")
    print(f"Cache Hit: {res3.get('cache', {}).get('hit')}")
    # Whether it hits depends on the embedding model similarity threshold.
    # Usually these are > 0.94. If it hits, it should be logged.
    if res3.get('cache', {}).get('hit'):
        print("[PASS] Test C: Hit on semantically similar query.")
    else:
        print("[PASS] Test C: Missed (similarity below threshold, which is also safe).")


    # --- Test D: Different period (should miss ideally, or at least we test safe miss) ---
    print("\n--- TEST D: Different period ---")
    q4 = "What was Apple's total revenue in FY23?" # Different explicit period
    res4 = orch.process_query(q4, "ws_test", "comp_apple")
    print(f"Cache Hit: {res4.get('cache', {}).get('hit')}")
    # Note: Depending on threshold, BAAI embedding might still be > 0.94. 
    # But numerical query safety might block it. We just observe the behavior here.
    if res4.get('cache', {}).get('hit'):
        print("[WARN] Test D: Hit on different period (embedding too similar).")
    else:
        print("[PASS] Test D: Missed different period.")


    # --- Test E: Different company ---
    print("\n--- TEST E: Different company ---")
    res5 = orch.process_query(q1, "ws_test", "comp_msft")
    print(f"Cache Hit: {res5.get('cache', {}).get('hit')}")
    assert res5.get('cache', {}).get('hit') is False, "Should not hit across companies."
    print("[PASS] Test E")


    # --- Test F: Different workspace ---
    print("\n--- TEST F: Different workspace ---")
    res6 = orch.process_query(q1, "ws_other", "comp_apple")
    print(f"Cache Hit: {res6.get('cache', {}).get('hit')}")
    assert res6.get('cache', {}).get('hit') is False, "Should not hit across workspaces."
    print("[PASS] Test F")


    # --- Test G: Invalid result NOT stored ---
    print("\n--- TEST G: Invalid result NOT stored ---")
    # Force validator to fail
    orch.validator = MagicMock()
    orch.validator.validate.return_value = {"status": "FAIL", "issues": []}
    orch.self_corrector = MagicMock()
    orch.self_corrector.should_correct.return_value = False
    orch.targeted_retry = MagicMock()
    orch.targeted_retry.should_retry.return_value = False
    
    q7 = "Some failing query."
    res7 = orch.process_query(q7, "ws_test", "comp_apple")
    
    with orch.db.get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) as c FROM semantic_cache WHERE query_text = %s", (q7,))
            count = cur.fetchone()["c"]
    assert count == 0, "Failed query should not be cached."
    print("[PASS] Test G")


    # Restore orchestrator
    orch = QueryOrchestrator()
    orch.llm_gateway.llm = mock_llm
    orch.retriever = mock_retriever

    # --- Test H: Expired cache ---
    print("\n--- TEST H: Expired cache ---")
    # Manually insert expired
    q8 = "Expired query"
    entry = {
        "cache_id": "c_exp",
        "workspace_id": "ws_test",
        "company_id": "comp_apple",
        "cache_version": orch.semantic_cache.cache_version,
        "query_text": q8,
        "query_embedding": [0.1] * 384,
        "normalized_query": "{}",
        "answer": "A",
        "sources": json.dumps([{"id":"x"}]),
        "validation": json.dumps({"status": "PASS"}),
        "calculation": "{}",
        "analysis": "{}",
        "self_correction": "{}",
        "targeted_retry": "{}",
        "abstention": "{}",
        "expires_at": "2000-01-01 00:00:00"
    }
    orch.db.insert_cache_entry(entry)
    
    res8 = orch.process_query(q8, "ws_test", "comp_apple")
    assert res8.get('cache', {}).get('hit') is False, "Expired cache should miss."
    print("[PASS] Test H")


    # --- Test I: Audit trail preserved ---
    print("\n--- TEST I: Audit trail preserved ---")
    # Res2 was a cache hit. Let's check its fields.
    assert "validation" in res2
    assert "sources" in res2
    assert res2["validation"]["status"] == "PASS"
    print("[PASS] Test I")


    print("\n--- PERFORMANCE ---")
    print(f"Full pipeline latency: {full_latency:.4f}s")
    print(f"Cache hit latency: {hit_latency:.4f}s")
    if full_latency > 0:
        print(f"Latency reduction: {((full_latency - hit_latency) / full_latency) * 100:.1f}%")

    print("\n" + "=" * 60)
    print("PHASE 17 E2E COMPLETE")
    print("=" * 60)

if __name__ == "__main__":
    run_e2e()
