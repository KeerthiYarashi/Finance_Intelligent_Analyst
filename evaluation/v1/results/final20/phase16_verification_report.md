# Phase 16 — Abstention Verification

## Summary
The Abstention Layer (Phase 16) has been successfully implemented. It establishes an explicit boundary at the end of the orchestration pipeline that prevents the system from returning unsupported answers when evidence validation and recovery attempts fail. It consumes the final validation state after Phase 15 Targeted Retry and deterministically decides whether to present the answer or explicitly abstain with a clear, user-facing reason.

## Implementation: PASS

### Decision policy
PASS → answer: PASS
UNCERTAIN → abstain: PASS
FAIL after recovery → abstain: PASS
Insufficient evidence → abstain: PASS
Numerical insufficient inputs: PASS
Successful recovery → no abstention: PASS
Audit trail: PASS

### Test Coverage (actually executed)
Unit tests: 21/21 PASS
E2E tests: 8/8 PASS

### Regressions (actually executed)
Phase 4-9 regression: NOT RUN (no code changes)
Phase 10 regression: INDIRECTLY VERIFIED (E2E full pipeline exercise)
Phase 11 regression: PASS (10/10)
Phase 12 regression: PASS (13/13)
Phase 13 regression: PASS (16/16)
Phase 14 regression: PASS (10/10)
Phase 15 regression: PASS (17/17)

## Database changes
NONE

## Architecture changes
NONE
(The Abstention Policy was integrated directly into the `QueryOrchestrator` after `TargetedRetry`, adhering perfectly to the frozen pipeline constraint.)

## Known limitations
1. **Conservative Heuristics**: As the Phase 13 Evidence Validator has known limitations around heuristic lexical matching for currency amounts, Phase 16 will deterministically abstain when those false-positives result in final validation failures. 
2. **No Fallback Knowledge**: In cases of `INSUFFICIENT_EVIDENCE`, the system is strictly bound to abstain and cannot rely on LLM prior knowledge to answer the question, even if the question is factual and commonly known (e.g. "Who is the CEO?"). This is a necessary architectural constraint for an evidence-grounded system.

## Research interpretation
Phase 16 introduces an explicit abstention boundary that prevents the system from returning unsupported answers after evidence validation and bounded recovery attempts fail. It does not magically eliminate hallucinations at the generation level, but it deterministically blocks unvalidated generation artifacts from reaching the user, converting potential hallucinations into transparent abstentions. This finalizes the system's focus on evidence-based reliability. 
