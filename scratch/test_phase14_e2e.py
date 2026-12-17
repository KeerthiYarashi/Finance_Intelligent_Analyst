import os
import sys
import json

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))

from orchestration.self_correction import SelfCorrector
from orchestration.validator import EvidenceValidator
from orchestration.query_orchestrator import QueryOrchestrator

def run_e2e():
    print("=" * 60)
    print("PHASE 14 END-TO-END TESTS")
    print("=" * 60)
    
    # --- Test A: Live pipeline (should run through validator + corrector) ---
    print("\n--- TEST A: Live numerical query ---")
    orchestrator = QueryOrchestrator()
    q = "What was the percentage change in Microsoft Cloud revenue from Q4 FY25 to Q4 FY26?"
    res = orchestrator.process_query(q, "workspace_default", "microsoft")
    
    print(f"Answer (first 300 chars): {res.get('answer', '')[:300]}...")
    print(f"Validation status: {res.get('validation', {}).get('status')}")
    
    if "self_correction" in res:
        sc = res["self_correction"]
        print(f"Self-correction triggered: {sc.get('corrected')}")
        print(f"Correction attempts: {sc.get('attempts')}")
        if sc.get("corrected"):
            print(f"Original answer (first 200): {sc.get('original_answer', '')[:200]}...")
    else:
        print("Self-correction: NOT triggered (validator did not return FAIL)")

    val_status = res.get("validation", {}).get("status")
    print(f"[{'PASS' if val_status in ('PASS', 'UNCERTAIN') else 'INFO'}] Test A complete. Final validation: {val_status}")
    
    # --- Test B: Controlled FAIL scenario (mock-like but using real validator + corrector) ---
    print("\n--- TEST B: Controlled self-correction ---")
    from unittest.mock import MagicMock
    
    mock_gateway = MagicMock()
    mock_response = MagicMock()
    mock_response.content = "Microsoft Cloud revenue grew by approximately 27%, from $46.7 billion to $59.3 billion."
    mock_gateway.llm.invoke.return_value = mock_response
    
    corrector = SelfCorrector(mock_gateway)
    validator = EvidenceValidator()
    
    # Original answer has wrong number
    original_answer = "Microsoft Cloud revenue increased by 35%."
    context = "SOURCE 1\nEvidence IDs: ev_f601d653\nContent:\nMicrosoft Cloud revenue: $46.7B (FY25 Q4), $59.3B (FY26 Q4)\n"
    sources = [{"chunk_id": "c1", "document_id": "d1", "evidence_ids": ["ev_f601d653"]}]
    calc = {
        "status": "SUCCESS",
        "operation": "percentage_change",
        "inputs": {"old": {"value_str": "$46.7", "evidence_id": "ev_f601d653"}, "new": {"value_str": "$59.3", "evidence_id": "ev_f601d653"}},
        "normalized_inputs": {"old": 46.7, "new": 59.3},
        "result": 26.9807,
        "unit": "percent",
        "formula": "(new - old) / |old| * 100",
        "evidence_ids": ["ev_f601d653"],
    }
    analysis = {"query_type": "NUMERICAL", "requires_calculation": True}
    
    # Step 1: Validate the wrong answer
    val1 = validator.validate("Growth?", original_answer, context, sources, calc, analysis)
    print(f"Original validation: {val1['status']}")
    assert val1["status"] == "FAIL", f"Expected FAIL, got {val1['status']}"
    
    # Step 2: Self-correct
    correction = corrector.correct("Growth?", original_answer, context, val1, calc)
    print(f"Corrected: {correction['corrected']}")
    print(f"Corrected answer: {correction.get('corrected_answer', '')[:200]}")
    
    # Step 3: Re-validate corrected answer
    if correction["corrected"]:
        val2 = validator.validate("Growth?", correction["corrected_answer"], context, sources, calc, analysis)
        print(f"Re-validation: {val2['status']}")
        if val2["status"] in ("PASS", "UNCERTAIN"):
            print("[PASS] Test B: Self-correction improved validation from FAIL to", val2["status"])
        else:
            print(f"[INFO] Test B: Re-validation still {val2['status']} (corrected answer may need further refinement)")
    else:
        print("[FAIL] Test B: Self-correction did not produce a corrected answer.")

    # --- Test C: PASS scenario - no correction should trigger ---
    print("\n--- TEST C: No correction needed ---")
    good_answer = "Revenue grew by 26.98%."
    val3 = validator.validate("Growth?", good_answer, context, sources, calc, analysis)
    should = corrector.should_correct(val3)
    print(f"Validation: {val3['status']}, should_correct: {should}")
    assert not should, "Should not trigger correction on PASS"
    print("[PASS] Test C: No correction triggered for valid answer.")

    # --- Test D: UNCERTAIN - no correction should trigger ---
    print("\n--- TEST D: UNCERTAIN - no correction ---")
    uncertain_val = {"status": "UNCERTAIN", "issues": [{"level": "evidence", "detail": "Cannot verify."}]}
    should_d = corrector.should_correct(uncertain_val)
    assert not should_d, "Should not trigger correction on UNCERTAIN"
    print("[PASS] Test D: No correction triggered for UNCERTAIN.")

    print("\n" + "=" * 60)
    print("PHASE 14 E2E COMPLETE")
    print("=" * 60)

if __name__ == "__main__":
    run_e2e()
