import os
import sys
import json

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))

from orchestration.query_orchestrator import QueryOrchestrator

def run_e2e():
    print("=" * 50)
    print("PHASE 12 END-TO-END TEST")
    print("=" * 50)
    
    orchestrator = QueryOrchestrator()
    ws = "workspace_default"
    co = "microsoft"
    q = "What was the percentage change in Microsoft Cloud revenue from Q4 FY25 to Q4 FY26?"
    
    print(f"Query: {q}\n")
    
    try:
        res = orchestrator.process_query(q, ws, co)
        
        print("--- ANALYSIS ---")
        print(json.dumps(res.get("analysis", {}), indent=2))
        
        print("\n--- CALCULATION ---")
        if "calculation" in res:
            print(json.dumps(res["calculation"], indent=2))
        else:
            print("No calculation performed.")
            
        print("\n--- FINAL ANSWER ---")
        print(res.get("answer", ""))
        
        if "calculation" in res and res["calculation"].get("status") == "SUCCESS":
            print("\n[PASS] E2E Calculation Successful!")
        else:
            print("\n[FAIL] E2E Calculation missed or failed.")
            
    except Exception as e:
        print(f"[FAIL] Error: {e}")

if __name__ == "__main__":
    run_e2e()
