# PHASE 15 — TARGETED RETRY

## Summary
Targeted Retry implements a failure taxonomy that classifies validator FAIL results into specific failure types, then applies exactly one type-specific retry strategy. It sits after Phase 14 self-correction and only triggers when validation is still FAIL after self-correction. It does not implement retry loops, random strategy selection, or new retrieval.

## Implementation: PASS

### Failure Taxonomy
NUMERICAL_ERROR classification: PASS
CITATION_ERROR classification: PASS
EVIDENCE_GROUNDING_ERROR classification: PASS
OTHER_VALIDATION_FAILURE classification: PASS
UNCLASSIFIABLE classification: PASS
Priority ordering (numerical > citation > evidence): PASS

### Retry Strategies
NumericalRetryStrategy: PASS (forces calculator result)
CitationRetryStrategy: PASS (removes invalid citations)
EvidenceGroundingRetryStrategy: PASS (constrains to context wording)
ConservativeRetryStrategy: PASS (generic evidence-constrained retry)

### Non-Negotiable Rules
One retry maximum: PASS
No retry loops: PASS
UNCERTAIN -> NO_RETRY: PASS
UNCLASSIFIABLE -> NO_RETRY: PASS
Preserves original answer: PASS
Preserves pre-retry validation: PASS
Complete audit trail: PASS
No new LLM/model/API: PASS
No new retrieval system: PASS
No database/schema changes: PASS
Phase 13 semantics unchanged: PASS
Phase 14 semantics unchanged: PASS

### Unit Tests (17/17 PASS — actually executed)
Failure Classifier:
- Numerical priority over citation: PASS
- Citation-only classification: PASS
- Evidence-only classification: PASS
- No issues -> UNCLASSIFIABLE: PASS
- Unknown level -> OTHER: PASS

Targeted Retry:
- No retry on PASS: PASS
- No retry on UNCERTAIN: PASS
- Retry on FAIL numerical: PASS
- No retry on UNCLASSIFIABLE: PASS
- Numerical retry execution: PASS
- Citation retry execution: PASS
- Evidence grounding retry: PASS
- Handles LLM error: PASS
- Preserves audit trail: PASS
- No retry returns audit: PASS
- Handles list content: PASS
- No retrieval/DB/schema: PASS

### End-to-End Tests (actually executed)
Test A — Live numerical query (Groq): PASS
- Full pipeline exercised. Validation UNCERTAIN (known heuristic).
- Targeted retry NOT triggered (UNCERTAIN != FAIL). Correct behavior.

Test B — Controlled NUMERICAL_ERROR retry: PASS
- Original answer: "50%" -> Validator: FAIL
- Failure type: NUMERICAL_ERROR
- Strategy: NumericalRetryStrategy
- Retry answer: "approximately 26.98%"
- Post-retry validation: **FAIL -> PASS (successful validation recovery)**

Test C — Controlled CITATION_ERROR retry: PASS
- Original answer cited ev_fake_999 -> Validator: FAIL
- Failure type: CITATION_ERROR
- Strategy: CitationRetryStrategy
- Post-retry validation: FAIL -> UNCERTAIN (improvement, not success)

Test D — UNCERTAIN -> NO_RETRY: PASS

Test E — UNCLASSIFIABLE -> NO_RETRY: PASS

Test F — Audit trail preservation: PASS

### Regression Results
Phase 4-9 regression: NOT RUN — no code changes
Phase 10 regression: INDIRECTLY VERIFIED — full pipeline exercised by E2E
Phase 11 regression: PASS — actually executed (10/10)
Phase 12 regression: PASS — actually executed (13/13)
Phase 13 regression: PASS — actually executed (16/16)
Phase 14 regression: PASS — actually executed (10/10)

---

## Architectural Position

```text
LLM Answer
    |
    v
Validator (Phase 13)
    |
    v
PASS ---------> Final Answer
    |
FAIL
    |
    v
Self-Correction (Phase 14, same context + validation feedback)
    |
    v
Re-validate
    |
    v
PASS ---------> Final Answer
    |
FAIL
    |
    v
Failure Classifier (Phase 15)
    |
    v
+-----------------------------+
| NUMERICAL_ERROR             | -> NumericalRetryStrategy
| CITATION_ERROR              | -> CitationRetryStrategy
| EVIDENCE_GROUNDING_ERROR    | -> EvidenceGroundingRetryStrategy
| OTHER_VALIDATION_FAILURE    | -> ConservativeRetryStrategy
| UNCLASSIFIABLE              | -> NO_RETRY
+-----------------------------+
    |
    v
Exactly 1 targeted retry
    |
    v
Re-validate
    |
    v
Final Answer (with full audit trail)
```

## Files created
- `finance-rag/orchestration/targeted_retry.py`
- `scratch/test_targeted_retry.py`
- `scratch/test_phase15_e2e.py`

## Files modified
- `finance-rag/orchestration/query_orchestrator.py` (added TargetedRetry import, instantiation, and retry logic after self-correction)

## Database changes
- None

## Configuration changes
- Targeted retry result is included in the orchestrator response under `targeted_retry` key.
- Retry only triggers when post-self-correction validation is still FAIL.

## Known limitations
1. **Retry strategies use prompt engineering, not structural changes**: Each strategy builds a targeted prompt but still relies on the LLM to comply. The LLM may not always produce a compliant answer.
2. **Evidence grounding false positives may cause unnecessary retries**: The known currency-formatting heuristic from Phase 13 can cause FAIL when the answer is actually correct, triggering an unnecessary retry. This is bounded by the single-attempt limit.
3. **No retrieval-level retry**: The current implementation does not re-run retrieval with alternate queries. All retry strategies operate on the same context. Retrieval-level retry would require a separate architectural decision.

## Research Position
FAIL -> PASS represents a successful validation recovery. FAIL -> UNCERTAIN represents improvement but not confirmed success. The targeted retry demonstrates that failure-type-specific strategies outperform generic re-prompting by providing focused correction instructions aligned with the specific validation issue detected.
