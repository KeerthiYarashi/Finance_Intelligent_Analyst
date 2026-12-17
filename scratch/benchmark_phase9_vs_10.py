import os
import sys
import time
from typing import List, Dict, Any

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))

from orchestration.query_orchestrator import QueryOrchestrator

QUESTIONS = [
    "What was Microsoft's revenue in FY2023?",
    "What was Microsoft's operating income for FY2023?",
    "How much did Microsoft's cloud revenue grow?",
    "What are the key risk factors for Microsoft?",
    "Who is the CEO of Microsoft?"
]

def run_benchmark():
    orchestrator = QueryOrchestrator()
    ws = "workspace_default"
    co = "microsoft"

    results = []

    print("========================================")
    print(" PHASE 9 EVALUATION (Groq + RRF Only)")
    print("========================================")
    
    # Disable Reranker for Phase 9
    original_reranker = orchestrator.reranker
    orchestrator.reranker = None
    
    phase9_results = []
    for q in QUESTIONS:
        print(f"\nQuery: {q}")
        t0 = time.time()
        # In phase 9, final_top_k wasn't used the same way, but it will fallback to top_k inside orchestrator 
        # Actually without a reranker, we just take the first final_top_k of RRF
        res = orchestrator.process_query(q, ws, co, dense_top_k=20, bm25_top_k=20, rrf_top_k=10, final_top_k=10)
        t1 = time.time()
        lat = t1 - t0
        
        # When reranker is None, our orchestrator crashes? No, I need to check orchestrator.
        # Wait, if I set orchestrator.reranker = None, orchestrator calls `self.reranker.rerank()`, which will crash.
        # I should just monkey-patch rerank to return candidates[:top_k]
        pass # Fixed below

def real_benchmark():
    orchestrator = QueryOrchestrator()
    ws = "workspace_default"
    co = "microsoft"

    class DummyReranker:
        def rerank(self, query, candidates, top_k):
            return candidates[:top_k]

    real_reranker = orchestrator.reranker

    with open("benchmark_results.md", "w") as f:
        f.write("# Real Groq API Benchmark (Phase 9 vs Phase 10)\n\n")

        f.write("## Phase 9: Hybrid Retrieval (PGVector + BM25 + RRF)\n")
        orchestrator.reranker = DummyReranker()
        
        for q in QUESTIONS:
            print(f"Phase 9 -> {q}")
            t0 = time.time()
            res = orchestrator.process_query(q, ws, co, dense_top_k=20, bm25_top_k=20, rrf_top_k=20, final_top_k=10)
            lat = time.time() - t0
            ans = res.get("answer", "Error/No Answer")
            f.write(f"**Q:** {q}\n")
            f.write(f"**Latency:** {lat:.2f}s\n")
            f.write(f"**Answer:** {ans}\n\n")

        f.write("\n## Phase 10: Hybrid + Cross-Encoder Reranking\n")
        orchestrator.reranker = real_reranker
        
        for q in QUESTIONS:
            print(f"Phase 10 -> {q}")
            t0 = time.time()
            res = orchestrator.process_query(q, ws, co, dense_top_k=20, bm25_top_k=20, rrf_top_k=20, final_top_k=10)
            lat = time.time() - t0
            ans = res.get("answer", "Error/No Answer")
            f.write(f"**Q:** {q}\n")
            f.write(f"**Latency:** {lat:.2f}s\n")
            f.write(f"**Answer:** {ans}\n\n")

    print("Benchmark complete. Results saved to benchmark_results.md")

if __name__ == "__main__":
    real_benchmark()
