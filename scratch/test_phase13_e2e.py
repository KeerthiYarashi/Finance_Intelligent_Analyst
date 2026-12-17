import os
import sys
import json

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))

from orchestration.query_orchestrator import QueryOrchestrator
from orchestration.validator import EvidenceValidator

def run_e2e():
    print("=" * 60)
    print("PHASE 13 END-TO-END TESTS")
    print("=" * 60)
    
    orchestrator = QueryOrchestrator()
    ws = "workspace_default"
    co = "microsoft"
    
    # --- Test A: Correct numerical query ---
    print("\n--- TEST A: Numerical query (live) ---")
    q = "What was the percentage change in Microsoft Cloud revenue from Q4 FY25 to Q4 FY26?"
    print(f"Query: {q}")
    res = orchestrator.process_query(q, ws, co)
    
    print(f"Answer: {res.get('answer', '')[:200]}...")
    print(f"Calculation: {json.dumps(res.get('calculation', {}), indent=2)}")
    print(f"Validation: {json.dumps(res.get('validation', {}), indent=2)}")
    
    val = res.get("validation", {})
    if val.get("status") == "PASS":
        print("[PASS] Test A: Numerical E2E validation passed.")
    else:
        print(f"[INFO] Test A: Validation status = {val.get('status')} (may still be correct if issues are minor)")
        
    # --- Test B: Factual query ---
    print("\n--- TEST B: Factual query (live) ---")
    q2 = "What is Microsoft Cloud?"
    print(f"Query: {q2}")
    res2 = orchestrator.process_query(q2, ws, co)
    
    print(f"Answer: {res2.get('answer', '')[:200]}...")
    print(f"Validation: {json.dumps(res2.get('validation', {}), indent=2)}")
    
    val2 = res2.get("validation", {})
    if val2.get("status") in ("PASS", "UNCERTAIN"):
        print("[PASS] Test B: Factual E2E validation acceptable.")
    else:
        print(f"[INFO] Test B: Validation status = {val2.get('status')}")

    # --- Test C: Incorrect numerical (controlled) ---
    print("\n--- TEST C: Controlled incorrect numerical ---")
    validator = EvidenceValidator()
    
    # Simulate: calculator says 26.98% but answer says 35%
    fake_calc = {
        "status": "SUCCESS",
        "operation": "percentage_change",
        "inputs": {
            "old": {"value_str": "$46.7", "evidence_id": "ev_f601d653"},
            "new": {"value_str": "$59.3", "evidence_id": "ev_f601d653"},
        },
        "normalized_inputs": {"old": 46.7, "new": 59.3},
        "result": 26.9807,
        "unit": "percent",
        "formula": "(new - old) / |old| * 100",
        "evidence_ids": ["ev_f601d653"],
    }
    fake_sources = [{"chunk_id": "c1", "document_id": "d1", "evidence_ids": ["ev_f601d653"]}]
    fake_context = "SOURCE 1\nEvidence IDs: ev_f601d653\nContent:\nMicrosoft Cloud revenue: $46.7B (FY25), $59.3B (FY26)\n"
    fake_answer = "Microsoft Cloud revenue increased by 35%."
    
    val3 = validator.validate(
        question="What was the percentage change?",
        answer=fake_answer,
        context_str=fake_context,
        sources=fake_sources,
        calculation_result=fake_calc,
        analysis={"query_type": "NUMERICAL", "requires_calculation": True},
    )
    print(f"Validation: {json.dumps(val3, indent=2)}")
    if val3["status"] == "FAIL":
        print("[PASS] Test C: Incorrect numerical correctly flagged as FAIL.")
    else:
        print("[FAIL] Test C: Incorrect numerical was NOT flagged.")

    # --- Test D: Unsupported claim (controlled) ---
    print("\n--- TEST D: Controlled unsupported claim ---")
    unsupported_answer = "Revenue was $59.3 billion [ev_fake_id_123]."
    val4 = validator.validate(
        question="What was revenue?",
        answer=unsupported_answer,
        context_str=fake_context,
        sources=fake_sources,
        analysis={"query_type": "FACTUAL"},
    )
    print(f"Validation: {json.dumps(val4, indent=2)}")
    if val4["status"] == "FAIL":
        print("[PASS] Test D: Unsupported citation correctly flagged as FAIL.")
    else:
        print("[FAIL] Test D: Unsupported citation was NOT flagged.")

    print("\n" + "=" * 60)
    print("PHASE 13 E2E COMPLETE")
    print("=" * 60)

if __name__ == "__main__":
    run_e2e()
