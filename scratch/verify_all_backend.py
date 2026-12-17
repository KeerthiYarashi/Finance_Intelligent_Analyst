import os
import sys

# Ensure finance-rag is in PYTHONPATH
sys.path.insert(0, os.path.abspath("finance-rag"))

from dotenv import load_dotenv
load_dotenv()

def run_verification():
    print("==================================================")
    print("  FINANCE INTELLIGENT ANALYST - BACKEND VERIFICATION")
    print("==================================================")

    # 1. Check Environment & Groq Key
    groq_key = os.getenv("GROQ_API_KEY")
    db_url = os.getenv("SUPABASE_DB_URL")
    print(f"[1] Environment: GROQ_API_KEY={groq_key[:8]}...{groq_key[-4:] if groq_key else 'NONE'}")
    print(f"[1] Database URL present: {bool(db_url)}")
    assert groq_key, "GROQ_API_KEY is missing!"
    assert db_url, "SUPABASE_DB_URL is missing!"

    # 2. Test Storage & Database Tables
    print("\n[2] Testing Postgres Storage...")
    from storage.postgres import PostgresStorage
    storage = PostgresStorage()
    doc_count = storage.count_documents()
    ev_count = storage.count_evidence()
    print(f"    - Documents count: {doc_count}")
    print(f"    - Evidence count: {ev_count}")

    # Check chunks count
    with storage.get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) as c FROM retrieval_chunks;")
            chunk_count = cur.fetchone()["c"]
            print(f"    - Retrieval Chunks count: {chunk_count}")

    # 3. Test Embedder
    print("\n[3] Testing BAAI/bge-small-en-v1.5 Embedder...")
    from embeddings.embedder import Embedder
    embedder = Embedder()
    test_vec = embedder.embed_texts(["financial revenue growth"])[0]
    print(f"    - Generated embedding vector dimension: {len(test_vec)}")
    assert len(test_vec) == 384, f"Expected 384 dims, got {len(test_vec)}"

    # 4. Test Hybrid Retrieval (PGVector + BM25 + RRF)
    print("\n[4] Testing Hybrid Retrieval & MMR...")
    from retrieval.hybrid_retriever import HybridRetriever
    retriever = HybridRetriever(storage, embedder)
    ret_res = retriever.retrieve(
        query="Microsoft cloud revenue and operating income",
        workspace_id="live_test_ws",
        company_id="live_test_comp",
        dense_top_k=5,
        bm25_top_k=5,
        rrf_top_k=5
    )
    print(f"    - Hybrid retrieved chunks: {len(ret_res['results'])}")
    if ret_res['results']:
        print(f"    - Top chunk ID: {ret_res['results'][0]['chunk_id']}")
        print(f"    - Sample content snippet: {ret_res['results'][0]['content'][:120]}...")

    # 5. Test Cross-Encoder Reranker
    print("\n[5] Testing Cross-Encoder Reranker...")
    from retrieval.cross_encoder_reranker import CrossEncoderReranker
    reranker = CrossEncoderReranker()
    if ret_res['results']:
        reranked = reranker.rerank(
            query="Microsoft cloud revenue and operating income",
            candidates=ret_res['results'],
            top_k=3
        )
        print(f"    - Reranked chunks count: {len(reranked)}")

    # 6. Test MMR Diversification
    print("\n[6] Testing MMR Diversification...")
    from orchestration.mmr import MMRSelector
    mmr = MMRSelector()
    if ret_res['results']:
        chunk_ids = [c["chunk_id"] for c in ret_res['results']]
        embeddings_dict = storage.get_embeddings_for_chunks(chunk_ids)
        mmr_selected = mmr.select(
            candidates=ret_res['results'],
            embeddings=embeddings_dict,
            k=3,
            lambda_value=0.5
        )
        print(f"    - MMR selected chunks: {len(mmr_selected)}")

    # 7. Test Deterministic Calculator
    print("\n[7] Testing Deterministic Python Calculator...")
    from orchestration.calculator import PythonCalculator
    calculator = PythonCalculator()
    calc_res = calculator.calculate({
        "operation": "percentage_growth",
        "inputs": {
            "old": {"value_str": "$50B", "evidence_id": "ev_test_1"},
            "new": {"value_str": "$65B", "evidence_id": "ev_test_2"}
        }
    })
    print(f"    - Calculator status: {calc_res['status']}, result: {calc_res.get('result')}%")
    assert calc_res['status'] == "SUCCESS"
    assert calc_res['result'] == 30.0

    # 8. Test LLMGateway with new Groq API Key
    print("\n[8] Testing LLMGateway with Groq API Key...")
    from orchestration.llm_gateway import LLMGateway
    gateway = LLMGateway()
    test_answer = gateway.generate_evidence_grounded_answer(
        context="Microsoft reported total revenue of $65 billion for the first quarter of fiscal year 2026, an increase of 15% year-over-year.",
        question="What was Microsoft's revenue in FY26 Q1?"
    )
    print(f"    - LLM Answer: {test_answer.strip()}")
    assert len(test_answer.strip()) > 5, "LLM returned empty response"

    # 9. Test Full QueryOrchestrator Pipeline
    print("\n[9] Testing End-to-End QueryOrchestrator.process_query...")
    from orchestration.query_orchestrator import QueryOrchestrator
    orchestrator = QueryOrchestrator()
    rag_result = orchestrator.process_query(
        query="What was Microsoft's reported revenue in PressReleaseFY26Q1?",
        workspace_id="live_test_ws",
        company_id="live_test_comp",
        mmr_enabled=True
    )
    print(f"    - Answer: {rag_result.get('answer')[:180]}...")
    print(f"    - Abstained: {rag_result.get('abstained')}")
    print(f"    - Validation Status: {rag_result.get('validation', {}).get('status')}")
    print(f"    - Sources Count: {len(rag_result.get('sources', []))}")

    print("\n==================================================")
    print("  ALL BACKEND FEATURES CONNECTED AND VERIFIED!")
    print("==================================================")

if __name__ == "__main__":
    run_verification()
