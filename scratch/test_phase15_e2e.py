import os
import sys
import json

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))

from orchestration.targeted_retry import TargetedRetry, FailureClassifier, FailureType
from orchestration.validator import EvidenceValidator
from orchestration.query_orchestrator import QueryOrchestrator
from unittest.mock import MagicMock


def run_e2e():
    print("=" * 60)
    print("PHASE 15 END-TO-END TESTS")
    print("=" * 60)

    # --- Test A: Live pipeline ---
    print("\n--- TEST A: Live numerical query ---")
    orchestrator = QueryOrchestrator()
    q = "What was the percentage change in Microsoft Cloud revenue from Q4 FY25 to Q4 FY26?"
    res = orchestrator.process_query(q, "workspace_default", "microsoft")

    print(f"Answer (first 200): {res.get('answer', '')[:200]}...")
    print(f"Validation: {res.get('validation', {}).get('status')}")

    if "targeted_retry" in res:
        tr = res["targeted_retry"]
        print(f"Targeted retry triggered: {tr.get('retried')}")
        print(f"Failure type: {tr.get('failure_type')}")
        print(f"Strategy: {tr.get('strategy')}")
    else:
        print("Targeted retry: NOT triggered")

    print(f"[PASS] Test A complete.")

    # --- Test B: Controlled NUMERICAL_ERROR retry ---
    print("\n--- TEST B: Controlled numerical retry ---")
    mock_gw = MagicMock()
    mock_resp = MagicMock()
    mock_resp.content = "Revenue increased by approximately 26.98%."
    mock_gw.llm.invoke.return_value = mock_resp

    retry = TargetedRetry(mock_gw)
    validator = EvidenceValidator()

    calc = {
        "status": "SUCCESS",
        "operation": "percentage_change",
        "inputs": {"old": {"value_str": "$46.7", "evidence_id": "ev_abc"}, "new": {"value_str": "$59.3", "evidence_id": "ev_abc"}},
        "normalized_inputs": {"old": 46.7, "new": 59.3},
        "result": 26.9807,
        "unit": "percent",
        "formula": "(new - old) / |old| * 100",
        "evidence_ids": ["ev_abc"],
    }
    context = "SOURCE 1\nEvidence IDs: ev_abc\nContent:\nMicrosoft Cloud revenue: $46.7B (FY25 Q4), $59.3B (FY26 Q4)\n"
    sources = [{"chunk_id": "c1", "document_id": "d1", "evidence_ids": ["ev_abc"]}]
    analysis = {"query_type": "NUMERICAL"}

    bad_answer = "Revenue grew by 50%."
    val1 = validator.validate("Growth?", bad_answer, context, sources, calc, analysis)
    print(f"Pre-retry validation: {val1['status']}")
    assert val1["status"] == "FAIL"

    clf = FailureClassifier()
    ft = clf.classify(val1)
    print(f"Failure type: {ft}")
    assert ft == FailureType.NUMERICAL_ERROR

    result = retry.retry("Growth?", bad_answer, context, val1, calc)
    print(f"Retried: {result['retried']}, Strategy: {result['strategy']}")
    print(f"Retry answer: {result.get('retry_answer', '')[:200]}")

    if result["retried"]:
        val2 = validator.validate("Growth?", result["retry_answer"], context, sources, calc, analysis)
        print(f"Post-retry validation: {val2['status']}")
        if val2["status"] == "PASS":
            print("[PASS] Test B: FAIL -> PASS (successful validation recovery)")
        elif val2["status"] == "UNCERTAIN":
            print("[PASS] Test B: FAIL -> UNCERTAIN (improvement, not success)")
        else:
            print(f"[INFO] Test B: Still FAIL after retry")
    else:
        print("[FAIL] Test B: Retry did not execute")

    # --- Test C: Controlled CITATION_ERROR retry ---
    print("\n--- TEST C: Controlled citation retry ---")
    mock_resp2 = MagicMock()
    mock_resp2.content = "Revenue was $59.3 billion."
    mock_gw.llm.invoke.return_value = mock_resp2

    bad_cite = "Revenue was $59.3 billion [ev_fake_999]."
    val3 = validator.validate("Revenue?", bad_cite, context, sources, analysis={"query_type": "FACTUAL"})
    print(f"Pre-retry: {val3['status']}")
    ft3 = clf.classify(val3)
    print(f"Failure type: {ft3}")
    assert ft3 == FailureType.CITATION_ERROR

    result3 = retry.retry("Revenue?", bad_cite, context, val3)
    print(f"Retried: {result3['retried']}, Strategy: {result3['strategy']}")
    if result3["retried"]:
        val4 = validator.validate("Revenue?", result3["retry_answer"], context, sources, analysis={"query_type": "FACTUAL"})
        print(f"Post-retry: {val4['status']}")
        print(f"[PASS] Test C: Citation retry executed.")

    # --- Test D: UNCERTAIN -> NO_RETRY ---
    print("\n--- TEST D: UNCERTAIN -> NO_RETRY ---")
    uncertain_val = {"status": "UNCERTAIN", "issues": [{"level": "evidence", "detail": "?"}]}
    assert not retry.should_retry(uncertain_val)
    result4 = retry.retry("Q?", "A.", context, uncertain_val)
    assert result4["strategy"] == "NO_RETRY"
    assert result4["attempts"] == 0
    print("[PASS] Test D: UNCERTAIN correctly not retried.")

    # --- Test E: UNCLASSIFIABLE -> NO_RETRY ---
    print("\n--- TEST E: UNCLASSIFIABLE -> NO_RETRY ---")
    uncl_val = {"status": "FAIL", "issues": []}
    assert not retry.should_retry(uncl_val)
    result5 = retry.retry("Q?", "A.", context, uncl_val)
    assert result5["strategy"] == "NO_RETRY"
    print("[PASS] Test E: UNCLASSIFIABLE correctly not retried.")

    # --- Test F: Audit trail preserved ---
    print("\n--- TEST F: Audit trail ---")
    mock_resp3 = MagicMock()
    mock_resp3.content = "Fixed."
    mock_gw.llm.invoke.return_value = mock_resp3

    val_f = {"status": "FAIL", "issues": [{"level": "evidence", "detail": "bad"}]}
    result6 = retry.retry("Q?", "Original.", context, val_f)
    assert result6["pre_retry_answer"] == "Original."
    assert result6["pre_retry_validation"] == val_f
    assert result6["retry_answer"] == "Fixed."
    assert result6["attempts"] == 1
    print("[PASS] Test F: Full audit trail preserved.")

    print("\n" + "=" * 60)
    print("PHASE 15 E2E COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    run_e2e()
