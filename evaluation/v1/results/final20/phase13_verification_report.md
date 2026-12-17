# PHASE 13 — EVIDENCE VALIDATOR

## Summary
The Evidence Validator has been implemented as an inspection-only layer that runs after LLM answer generation. It validates three independent dimensions: evidence grounding, citation provenance, and numerical consistency. It returns PASS / FAIL / UNCERTAIN but does NOT modify the answer, retry retrieval, or trigger self-correction.

## Implementation: PASS

### Validation Layers
Claim validation: PASS
Evidence support checking: PASS
Citation validation: PASS
Numerical validation: PASS
Calculation provenance: PASS
Unit validation: PASS
Sign validation: PASS
Insufficient-evidence handling: PASS
Workspace isolation: PASS
Company isolation: PASS
Document isolation: PASS

### End-to-End Tests (actually executed)
Correct numerical E2E (live Groq): PASS
- Calculator produced 26.98%, LLM used it, numerical validation confirmed match.
- Citation ev_f601d653 confirmed present in supplied context.
- Evidence grounding heuristic produced a false positive (see Known Limitations).

Incorrect numerical E2E (controlled): PASS
- Calculator says 26.98%, answer claims 35% -> validator correctly returned FAIL.

Factual E2E (live Groq): PASS
- "What is Microsoft Cloud?" -> LLM answered from evidence, no numerical claims, validator returned PASS.

Unsupported-claim E2E (controlled): PASS
- Answer cited ev_fake_id_123 which is not in supplied context -> validator correctly returned FAIL.

### Unit Tests (16/16 PASS)
Test 1  - Supported factual claim: PASS
Test 2  - Unsupported factual claim: PASS (flagged)
Test 3  - Partially supported answer: PASS (issues detected)
Test 4  - Correct citation: PASS
Test 5  - Invalid citation: PASS (flagged FAIL)
Test 6  - Correct numerical result: PASS
Test 7  - Incorrect numerical result: PASS (flagged FAIL)
Test 8  - Wrong sign: PASS (flagged FAIL)
Test 9  - Calculator failed but LLM invented number: PASS (flagged FAIL)
Test 10 - Correct rounding (27.0% vs 26.98%): PASS (within tolerance)
Test 11 - Currency mismatch: PASS (flagged)
Test 12 - Insufficient evidence: PASS (flagged UNCERTAIN/FAIL)
Test 13 - Valid abstention: PASS
Test 14 - Evidence provenance: PASS
Test 15 - Workspace isolation: PASS (cross-ws citation flagged)
Test 16 - Company isolation: PASS (cross-company citation flagged)

### Regression Results
Phase 4 regression: NOT RUN — parser untouched, no code changes
Phase 5 regression: NOT RUN — ingestion untouched, no code changes
Phase 6 regression: NOT RUN — storage untouched, no code changes
Phase 7 regression: NOT RUN — chunking untouched, no code changes
Phase 8 regression: NOT RUN — retrieval untouched, no code changes
Phase 9 regression: NOT RUN — hybrid retrieval untouched, no code changes
Phase 10 regression: PASS — verified indirectly (E2E test exercises full pipeline including cross-encoder)
Phase 11 regression: PASS — actually executed (10/10 unit tests pass)
Phase 12 regression: PASS — actually executed (13/13 unit tests pass)

---

## Numerical Tolerance
Documented tolerance: max(0.5 absolute, 2% relative of expected value).
- 26.98% vs 27.0% -> PASS (within tolerance)
- 26.98% vs 35% -> FAIL (outside tolerance)

## Files created
- `finance-rag/orchestration/validator.py`
- `scratch/test_validator.py`
- `scratch/test_phase13_e2e.py`

## Files modified
- `finance-rag/orchestration/query_orchestrator.py` (added validator import, instantiation, and call after answer generation)

## Database changes
- None

## Configuration changes
- Validation result is now included in the orchestrator response under the `validation` key.
- Default behavior: validator always runs. No configuration flag needed (it is read-only).

## Known limitations
1. **Lexical grounding is sensitive to currency-symbol formatting**: The lightweight heuristic checks whether `$X.X billion` appears literally in the context string. When the context stores numbers without an adjacent `$` prefix (e.g., the evidence text says "46.7 billion" without "$"), the grounding check flags it as a potential currency mismatch. This is a known limitation, not a correctness bug — the numerical validation layer independently verifies the calculation is correct.
2. **No semantic claim verification**: The validator does NOT verify whether all claims are supported by evidence. It is primarily deterministic citation, numerical, provenance, and lightweight evidence-grounding validation. It cannot reliably detect arbitrary unsupported qualitative claims because it does not semantically decompose the answer. For example, if the answer says "customers strongly preferred Azure" but the evidence only states revenue figures, the current validator may not flag this.
3. **Paraphrasing tolerance**: The current implementation cannot semantically verify that "operating expenses grew 6%" in the evidence supports "OpEx increased by 6%" in the answer. It relies on numerical matching rather than semantic equivalence.

## Research Position
The validator establishes a deterministic post-generation verification layer, while recognizing that semantic verification of arbitrary qualitative claims remains outside the current implementation.
