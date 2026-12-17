import os
import sys
import time
import json
from unittest.mock import MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))

from orchestration.query_orchestrator import QueryOrchestrator
from storage.postgres import PostgresStorage

def run_e2e():
    print("=" * 60)
    print("PHASE 19 END-TO-END LONG-TERM MEMORY TESTS")
    print("=" * 60)

    # Recreate DB schema
    db = PostgresStorage()
    conn = db.get_connection()
    cur = conn.cursor()
    # Ensure all previous tables exist
    for schema_file in ["schema_phase17.sql", "schema_phase18.sql", "schema_phase19.sql"]:
        with open(f"finance-rag/storage/{schema_file}", "r") as f:
            cur.execute(f.read())
            
    # clear tables for test isolation
    cur.execute("DELETE FROM company_memory;")
    cur.execute("DELETE FROM semantic_cache;")
    cur.execute("DELETE FROM conversation_turns;")
    cur.execute("DELETE FROM conversations;")
    cur.execute("DELETE FROM retrieval_chunks WHERE chunk_id IN ('c_fy24', 'c_fy25', 'c_fy26');")
    
    # Insert some dummy chunks into PostgreSQL so get_chunks_by_evidence_ids works
    # We will simulate that the hybrid retriever didn't find them, but memory did.
    cur.execute("""
        INSERT INTO documents (document_id, workspace_id, company_id, source_file, source_type, source_hash)
        VALUES 
        ('doc1', 'ws1', 'co1', 'file1.pdf', 'pdf', 'h1'),
        ('doc2', 'ws1', 'co1', 'file2.pdf', 'pdf', 'h2'),
        ('doc3', 'ws1', 'co1', 'file3.pdf', 'pdf', 'h3')
        ON CONFLICT DO NOTHING;
        
        INSERT INTO retrieval_chunks (chunk_id, document_id, workspace_id, company_id, content, evidence_ids, chunk_type)
        VALUES 
        ('c_fy24', 'doc1', 'ws1', 'co1', 'Microsoft FY24 revenue was $211B', '["ev_fy24"]'::jsonb, 'text'),
        ('c_fy25', 'doc2', 'ws1', 'co1', 'Microsoft FY25 revenue was $245B', '["ev_fy25"]'::jsonb, 'text'),
        ('c_fy26', 'doc3', 'ws1', 'co1', 'Microsoft FY26 revenue was $281B', '["ev_fy26"]'::jsonb, 'text')
        ON CONFLICT DO NOTHING;
    """)
    conn.commit()
    cur.close()
    conn.close()

    orch = QueryOrchestrator()
    
    mock_llm = MagicMock()
    orch.llm_gateway.llm = mock_llm
    
    # We mock the retriever to return standard chunks. 
    # But when memory rehydrates evidence IDs, they get appended!
    mock_retriever = MagicMock()
    orch.retriever = mock_retriever

    mock_validator = MagicMock()
    mock_validator.validate.return_value = {"status": "PASS", "issues": []}
    orch.validator = mock_validator

    ws = "ws1"
    comp = "co1"

    # --- Conversation A ---
    print("\n--- CONVERSATION A: FY24 Revenue ---")
    conv_a = "conv_A"
    mock_llm.invoke.return_value.content = "FY24 revenue was 211B."
    mock_retriever.retrieve.return_value = {"results": [{"chunk_id": "r1", "document_id": "doc_a", "evidence_ids": ["ev_fy24"]}]}
    # We simulate that RAG retrieved ev_fy24. The orchestrator will pass it out in sources.
    # The CompanyMemory should admit it.
    res_a = orch.process_query("What was Microsoft's revenue in FY24?", ws, comp, conversation_id=conv_a)
    print(f"Answer: {res_a['answer']}")
    
    # Verify memory admitted
    mem_res = orch.company_memory.get_relevant_memory(ws, comp, "What was Microsoft's revenue in FY24?")
    assert mem_res["hit"]
    assert "ev_fy24" in mem_res["records"][0]["source_evidence_ids"]
    print("[PASS] Conversation A created persistent company memory for FY24.")

    # --- Conversation B ---
    print("\n--- CONVERSATION B: FY25 Revenue ---")
    conv_b = "conv_B"
    mock_llm.invoke.return_value.content = "FY25 revenue was 245B."
    mock_retriever.retrieve.return_value = {"results": [{"chunk_id": "r2", "document_id": "doc_b", "evidence_ids": ["ev_fy25"]}]}
    res_b = orch.process_query("What was Microsoft's revenue in FY25?", ws, comp, conversation_id=conv_b)
    print(f"Answer: {res_b['answer']}")
    
    # Verify memory admitted
    mem_res = orch.company_memory.get_relevant_memory(ws, comp, "What was Microsoft's revenue in FY25?")
    assert mem_res["hit"]
    assert "ev_fy25" in mem_res["records"][0]["source_evidence_ids"]
    print("[PASS] Conversation B created persistent company memory for FY25.")

    # --- Conversation C ---
    print("\n--- CONVERSATION C: FY26 Revenue ---")
    conv_c = "conv_C"
    mock_llm.invoke.return_value.content = "FY26 revenue was 281B."
    mock_retriever.retrieve.return_value = {"results": [{"chunk_id": "r3", "document_id": "doc_c", "evidence_ids": ["ev_fy26"]}]}
    res_c = orch.process_query("What was Microsoft's revenue in FY26?", ws, comp, conversation_id=conv_c)
    print(f"Answer: {res_c['answer']}")
    
    # Verify memory admitted
    mem_res = orch.company_memory.get_relevant_memory(ws, comp, "What was Microsoft's revenue in FY26?")
    assert mem_res["hit"]
    assert "ev_fy26" in mem_res["records"][0]["source_evidence_ids"]
    print("[PASS] Conversation C created persistent company memory for FY26.")

    # --- Conversation D ---
    print("\n--- CONVERSATION D: Cross-period Historical Reasoning ---")
    conv_d = "conv_D"
    mock_llm.invoke.return_value.content = "The trend from FY24 to FY26 is upwards."
    
    # IMPORTANT: We mock the retriever here to return NO results for the hybrid retrieval.
    # If the system works, the long-term memory will rehydrate ev_fy24, ev_fy25, and ev_fy26,
    # append their chunks to the candidate pool, and RRF/Context Expansion will use them.
    mock_retriever.retrieve.return_value = {"results": []}
    
    res_d = orch.process_query("Compare Microsoft's revenue from FY24 to FY26.", ws, comp, conversation_id=conv_d)
    
    # Check that sources contain the rehydrated chunks
    source_chunk_ids = [s["chunk_id"] for s in res_d["sources"]]
    print(f"Sources used for answer: {source_chunk_ids}")
    
    assert "c_fy24" in source_chunk_ids, "FY24 evidence was not rehydrated by long-term memory!"
    assert "c_fy25" in source_chunk_ids, "FY25 evidence was not rehydrated by long-term memory!"
    assert "c_fy26" in source_chunk_ids, "FY26 evidence was not rehydrated by long-term memory!"
    
    print("[PASS] Conversation D successfully retrieved and rehydrated historical company memory across previous conversations.")

    print("\n============================================================")
    print("PHASE 19 E2E COMPLETE")
    print("============================================================")

if __name__ == "__main__":
    run_e2e()
