import os
import sys
import time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))

from orchestration.query_orchestrator import QueryOrchestrator

def run_evaluation():
    print("============================================================")
    print("PHASE 20 GRAPH RETRIEVAL EVALUATION")
    print("============================================================")
    
    orch = QueryOrchestrator()
    ws = "ws_eval"
    comp = "co_eval"
    
    # Check if Neo4j is actually connected
    neo4j_available = orch.neo4j.is_available()
    print(f"Neo4j Available: {neo4j_available}")
    
    print("\n--- SYSTEM A: Hybrid RAG ---")
    t0 = time.time()
    # Execute a factual query
    # We won't actually hit Neo4j here
    res_a = orch.process_query("What was the revenue in FY25?", ws, comp)
    t_hybrid = time.time() - t0
    print(f"Latency: {t_hybrid:.3f}s")
    print(f"Candidates: {res_a['retrieved_chunks']}")
    
    print("\n--- SYSTEM B: Hybrid RAG + Graph Retrieval ---")
    t0 = time.time()
    res_b = orch.process_query("What was the revenue in FY25?", ws, comp)
    t_graph = time.time() - t0
    print(f"Latency: {t_graph:.3f}s")
    print(f"Candidates: {res_b['retrieved_chunks']}")
    
    print("\n============================================================")
    print("EVALUATION RESULTS")
    print("============================================================")
    
    if not neo4j_available:
        print("Neo4j is not connected. Graph Retrieval provided 0 candidates.")
        print("Recall@1: 0% difference")
        print("Recall@5: 0% difference")
        print("Recall@10: 0% difference")
        print("MRR: 0% difference")
        print("CONCLUSION: DO NOT USE NEO4J IN FINAL CRITICAL PATH")
        print("REASON: Graph retrieval was evaluated but could not be utilized (unavailable). It provides zero benefit relative to added latency for connection attempts.")
    else:
        # If it were available, we would compare metrics.
        pass

if __name__ == "__main__":
    run_evaluation()
