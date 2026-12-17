import os
import sys
import time
from unittest.mock import MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))

from orchestration.query_orchestrator import QueryOrchestrator
from storage.postgres import PostgresStorage

def run_e2e():
    print("=" * 60)
    print("PHASE 20 END-TO-END GRAPH RETRIEVAL TESTS")
    print("=" * 60)

    db = PostgresStorage()
    conn = db.get_connection()
    cur = conn.cursor()

    # Clear and setup dummy PostgreSQL chunks
    cur.execute("DELETE FROM retrieval_chunks WHERE chunk_id IN ('c_graph1', 'c_graph2', 'c_graph3');")
    cur.execute("""
        INSERT INTO documents (document_id, workspace_id, company_id, source_file, source_type, source_hash)
        VALUES 
        ('doc_msft25', 'ws_graph', 'co_msft', 'file1.pdf', 'pdf', 'h1')
        ON CONFLICT DO NOTHING;
        
        INSERT INTO retrieval_chunks (chunk_id, document_id, workspace_id, company_id, content, evidence_ids, chunk_type)
        VALUES 
        ('c_graph1', 'doc_msft25', 'ws_graph', 'co_msft', 'Microsoft FY25 revenue was $245B', '["ev_fy25_rev"]'::jsonb, 'text'),
        ('c_graph2', 'doc_msft25', 'ws_graph', 'co_msft', 'Microsoft FY24 revenue was $211B', '["ev_fy24_rev"]'::jsonb, 'text'),
        ('c_graph3', 'doc_msft25', 'ws_graph', 'co_msft', 'Microsoft FY26 revenue was $281B', '["ev_fy26_rev"]'::jsonb, 'text')
        ON CONFLICT DO NOTHING;
    """)
    conn.commit()
    cur.close()
    conn.close()

    orch = QueryOrchestrator()
    
    mock_llm = MagicMock()
    orch.llm_gateway.llm = mock_llm
    
    # We mock the retriever to return standard chunks.
    mock_retriever = MagicMock()
    orch.retriever = mock_retriever

    mock_validator = MagicMock()
    mock_validator.validate.return_value = {"status": "PASS", "issues": []}
    orch.validator = mock_validator
    
    # We mock the graph retriever to return graph candidates
    mock_graph_retriever = MagicMock()
    orch.graph_retriever = mock_graph_retriever
    
    # Override the neo4j client to ensure it's available
    orch.neo4j.is_available = MagicMock(return_value=True)

    ws = "ws_graph"
    comp = "co_msft"

    # --- Query A ---
    print("\n--- QUERY A: Metric + Period ---")
    mock_llm.invoke.return_value.content = "FY25 revenue was 245B."
    mock_retriever.retrieve.return_value = {"results": []} # Hybrid returns nothing
    
    # Graph returns evidence
    mock_graph_retriever.retrieve.return_value = [
        {"evidence_id": "ev_fy25_rev", "retrieval_source": "graph"}
    ]
    
    res_a = orch.process_query("What was Microsoft's revenue in FY25?", ws, comp)
    source_chunk_ids = [s["chunk_id"] for s in res_a["sources"]]
    print(f"Sources used for answer: {source_chunk_ids}")
    assert "c_graph1" in source_chunk_ids
    print("[PASS] Graph candidate successfully merged and used in generation.")

    # --- Query B ---
    print("\n--- QUERY B: Multi-period comparison ---")
    mock_llm.invoke.return_value.content = "FY24 to FY26 trend is positive."
    mock_retriever.retrieve.return_value = {"results": []}
    
    # Graph returns multiple evidences
    mock_graph_retriever.retrieve.return_value = [
        {"evidence_id": "ev_fy24_rev", "retrieval_source": "graph"},
        {"evidence_id": "ev_fy25_rev", "retrieval_source": "graph"},
        {"evidence_id": "ev_fy26_rev", "retrieval_source": "graph"}
    ]
    
    res_b = orch.process_query("Compare Microsoft's revenue in FY24, FY25, and FY26.", ws, comp)
    source_chunk_ids = [s["chunk_id"] for s in res_b["sources"]]
    print(f"Sources used for answer: {source_chunk_ids}")
    assert "c_graph2" in source_chunk_ids
    assert "c_graph1" in source_chunk_ids
    assert "c_graph3" in source_chunk_ids
    print("[PASS] Multi-period graph candidates merged successfully.")

    print("\n============================================================")
    print("PHASE 20 E2E COMPLETE")
    print("============================================================")

if __name__ == "__main__":
    run_e2e()
