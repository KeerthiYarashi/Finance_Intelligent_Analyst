import os
import sys
import json
import time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'finance-rag')))

from orchestration.query_orchestrator import QueryOrchestrator
from storage.postgres import PostgresStorage

# We monkeypatch the retrieval pipeline to drop visual_evidence for Baseline A
def patch_baseline(orchestrator: QueryOrchestrator):
    original_search = orchestrator.retriever.db.search_chunks
    original_bm25 = orchestrator.retriever.bm25.retrieve
    
    def mock_search_chunks(workspace_id, company_id, query_embedding, limit=5):
        res = original_search(workspace_id, company_id, query_embedding, limit=limit*2) # overfetch to filter
        return [r for r in res if r.get('chunk_type') != 'visual_evidence'][:limit]
        
    def mock_bm25(query, workspace_id, company_id, top_k=20):
        res = original_bm25(query, workspace_id, company_id, top_k=top_k*2)
        return [r for r in res if r.get('chunk_type') != 'visual_evidence'][:top_k]

    orchestrator.retriever.db.search_chunks = mock_search_chunks
    orchestrator.retriever.bm25.retrieve = mock_bm25
    return original_search, original_bm25

def unpatch_baseline(orchestrator, original_search, original_bm25):
    orchestrator.retriever.db.search_chunks = original_search
    orchestrator.retriever.bm25.retrieve = original_bm25

def run_eval():
    print("="*60)
    print("PHASE 22 - VISUAL MULTIMODAL EVALUATION")
    print("="*60)
    
    orchestrator = QueryOrchestrator()
    
    q_path = os.path.join(os.path.dirname(__file__), "visual_questions.json")
    with open(q_path, "r") as f:
        questions = json.load(f)
        
    results = {"baseline": [], "vlm": []}
    
    # SYSTEM A: Baseline
    print("\n--- Running System A: Text/Table Baseline ---")
    orig_s, orig_b = patch_baseline(orchestrator)
    for q in questions:
        print(f"\nQ: {q['question']}")
        t0 = time.time()
        try:
            # Bypass cache for eval
            resp = orchestrator.process_query(
                query=q['question'],
                workspace_id="workspace_default",
                company_id="microsoft"
            )
            lat = time.time() - t0
            val_status = resp.get('validation', {}).get('status', 'ERROR')
            print(f"  Valid={val_status} | Abstained={resp.get('abstained', False)}")
            results["baseline"].append({"id": q["id"], "valid": val_status, "abstained": resp.get('abstained', False), "latency": lat})
        except Exception as e:
            print(f"  Error: {e}")
            results["baseline"].append({"id": q["id"], "error": str(e)})
            
    unpatch_baseline(orchestrator, orig_s, orig_b)
    
    # SYSTEM B: VLM Pipeline
    print("\n--- Running System B: VLM-Assisted Pipeline ---")
    for q in questions:
        print(f"\nQ: {q['question']}")
        t0 = time.time()
        try:
            resp = orchestrator.process_query(
                query=q['question'],
                workspace_id="workspace_default",
                company_id="microsoft"
            )
            lat = time.time() - t0
            val_status = resp.get('validation', {}).get('status', 'ERROR')
            print(f"  Valid={val_status} | Abstained={resp.get('abstained', False)}")
            results["vlm"].append({"id": q["id"], "valid": val_status, "abstained": resp.get('abstained', False), "latency": lat})
        except Exception as e:
            print(f"  Error: {e}")
            results["vlm"].append({"id": q["id"], "error": str(e)})
            
    print("\n" + "="*60)
    print("RESULTS AGGREGATION")
    print("="*60)
    
    def summarize(res_list):
        passed = sum(1 for r in res_list if r.get("valid") == "PASS")
        abstain = sum(1 for r in res_list if r.get("abstained"))
        errs = sum(1 for r in res_list if "error" in r)
        lats = [r["latency"] for r in res_list if "latency" in r]
        avg_lat = sum(lats)/len(lats) if lats else 0
        return passed, abstain, errs, avg_lat

    bp, ba, be, blat = summarize(results["baseline"])
    vp, va, ve, vlat = summarize(results["vlm"])
    
    print(f"{'Metric':<20} {'Baseline':>10} {'VLM':>10}")
    print("-" * 42)
    print(f"{'Valid PASS':<20} {bp:>10} {vp:>10}")
    print(f"{'Abstained':<20} {ba:>10} {va:>10}")
    print(f"{'Errors':<20} {be:>10} {ve:>10}")
    print(f"{'Avg Latency (s)':<20} {blat:>10.2f} {vlat:>10.2f}")
    print("="*60)
    
    with open(os.path.join(os.path.dirname(__file__), "phase22_results.json"), "w") as f:
        json.dump(results, f, indent=2)

if __name__ == "__main__":
    run_eval()
