"""
PHASE 21.1 — MMR DOWNSTREAM VALIDATION
Compares:
A: Baseline (Cross-Encoder only)
B: MMR (lambda = 0.50)

Runs the full end-to-end query processing (including LLM answer generation, validation, and abstention).
Uses the same 20-question benchmark from questions_final20.json.
"""
import os
import sys
import json
import time
import copy

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'finance-rag')))

from orchestration.query_orchestrator import QueryOrchestrator

WS = "workspace_default"
CO = "microsoft"

def run():
    base_dir = os.path.dirname(__file__)
    output_dir = os.path.join(base_dir, "results", "final20", "phase21_downstream")
    os.makedirs(output_dir, exist_ok=True)

    with open(os.path.join(base_dir, "questions_final20.json"), "r") as f:
        questions = json.load(f)

    print("=" * 70)
    print("PHASE 21.1 — MMR DOWNSTREAM VALIDATION (E2E)")
    print("=" * 70)

    orchestrator = QueryOrchestrator()
    
    results = []

    for q in questions:
        qid = q["question_id"]
        if not q["answerable"]:
            continue
            
        print(f"\n--- {qid}: {q['question'][:60]}... ---")
        
        # ═══ SYSTEM A: Baseline ═══
        t0 = time.time()
        # Clear cache to prevent contamination
        orchestrator.db.get_connection().cursor().execute("DELETE FROM semantic_cache;")
        
        try:
            res_a = orchestrator.process_query(
                query=q["question"], 
                workspace_id=WS, 
                company_id=CO, 
                mmr_enabled=False
            )
        except Exception as e:
            res_a = {"error": str(e)}
        lat_a = time.time() - t0
        
        # Prevent rate limiting
        time.sleep(2)
        
        # ═══ SYSTEM B: MMR 0.50 ═══
        t0 = time.time()
        orchestrator.db.get_connection().cursor().execute("DELETE FROM semantic_cache;")
        
        try:
            res_b = orchestrator.process_query(
                query=q["question"], 
                workspace_id=WS, 
                company_id=CO, 
                mmr_enabled=True,
                mmr_lambda=0.50
            )
        except Exception as e:
            res_b = {"error": str(e)}
        lat_b = time.time() - t0
        
        time.sleep(2)
        
        # Extract evaluation metrics
        val_a = res_a.get("validation", {})
        val_b = res_b.get("validation", {})
        
        print(f"  Baseline: Valid={val_a.get('status', 'ERROR')} | Abstained={res_a.get('abstained', False)} | Latency={lat_a:.2f}s")
        print(f"  MMR 0.50: Valid={val_b.get('status', 'ERROR')} | Abstained={res_b.get('abstained', False)} | Latency={lat_b:.2f}s")
        
        results.append({
            "question_id": qid,
            "baseline": {
                "answer": res_a.get("answer"),
                "abstained": res_a.get("abstained"),
                "validation_status": val_a.get("status"),
                "latency": lat_a
            },
            "mmr_0.50": {
                "answer": res_b.get("answer"),
                "abstained": res_b.get("abstained"),
                "validation_status": val_b.get("status"),
                "latency": lat_b
            }
        })
        
        # Save incrementally
        with open(os.path.join(output_dir, "downstream_eval_results.json"), "w") as f:
            json.dump(results, f, indent=2)

    # ═══ AGGREGATE ═══
    print("\n" + "=" * 70)
    print("DOWNSTREAM AGGREGATE RESULTS")
    print("=" * 70)
    
    n = len(results)
    if n == 0:
        print("No answerable questions evaluated.")
        return
        
    def count(sys, key, val): return sum(1 for r in results if r[sys].get(key) == val)
    def avg_lat(sys): return sum(r[sys].get("latency", 0) for r in results) / n
    
    a_pass = count("baseline", "validation_status", "PASS")
    b_pass = count("mmr_0.50", "validation_status", "PASS")
    
    a_abs = count("baseline", "abstained", True)
    b_abs = count("mmr_0.50", "abstained", True)
    
    print(f"{'Metric':<25} {'Baseline':>10} {'MMR 0.50':>10}")
    print("-" * 50)
    print(f"{'Validation PASS':<25} {a_pass:>10} {b_pass:>10}")
    print(f"{'Abstained':<25} {a_abs:>10} {b_abs:>10}")
    print(f"{'Avg Latency (s)':<25} {avg_lat('baseline'):>10.2f} {avg_lat('mmr_0.50'):>10.2f}")

    print("\nPhase 21.1 Downstream Evaluation Complete.")

if __name__ == "__main__":
    run()
