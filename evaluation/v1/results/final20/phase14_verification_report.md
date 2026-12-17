# PHASE 14 — SELF-CORRECTION

## Summary
The Self-Corrector has been implemented as a single-attempt re-prompting layer that triggers when the Evidence Validator returns FAIL. It re-prompts the same LLM with the same context plus specific validation feedback, then re-validates the corrected answer. It does NOT implement targeted retry, abstention redesign, or any retrieval modification.

## Implementation: PASS

### Core Behavior
Triggers on FAIL: PASS (only FAIL triggers correction)
Does not trigger on PASS: PASS
Does not trigger on UNCERTAIN: PASS (by design — insufficient info to correct)
Produces corrected answer: PASS
Preserves original answer: PASS
Includes calculator context in correction prompt: PASS
Handles LLM errors gracefully: PASS
Handles list-format LLM responses: PASS
No retrieval, no DB, no schema change: PASS
Re-validates corrected answer: PASS

### Unit Tests (10/10 PASS — actually executed)
Test 1  - No correction on PASS: PASS
Test 2  - No correction on UNCERTAIN: PASS
Test 3  - Correction triggers on FAIL: PASS
Test 4  - Correct produces answer: PASS
Test 5  - No correction without issues: PASS
Test 6  - Calculator context included in prompt: PASS
Test 7  - Handles LLM exception: PASS
Test 8  - Preserves original answer: PASS
Test 9  - Handles list content from LLM: PASS
Test 10 - No retrieval/DB/schema: PASS

### End-to-End Tests (actually executed)
Test A — Live numerical query (Groq): PASS
- Calculator produced 26.98%, LLM used it, validator returned UNCERTAIN (known heuristic limitation).
- Self-correction NOT triggered (UNCERTAIN ≠ FAIL). This is correct behavior.

Test B — Controlled incorrect numerical → self-correction: PASS
- Original answer: "35%" → Validator: FAIL
- Self-corrector re-prompted LLM with validation issues + calculator result (26.98%)
- Corrected answer: "approximately 27%, from $46.7 billion to $59.3 billion"
- Re-validation improved from FAIL to UNCERTAIN

Test C — No correction needed: PASS
- Correct answer "26.98%" → Validator PASS → should_correct = False

Test D — UNCERTAIN does not trigger correction: PASS
- UNCERTAIN status → should_correct = False

### Regression Results
Phase 4 regression: NOT RUN — no code changes to parser
Phase 5 regression: NOT RUN — no code changes to ingestion
Phase 6 regression: NOT RUN — no code changes to storage
Phase 7 regression: NOT RUN — no code changes to chunking
Phase 8 regression: NOT RUN — no code changes to retrieval
Phase 9 regression: NOT RUN — no code changes to hybrid retrieval
Phase 10 regression: INDIRECTLY VERIFIED — full pipeline exercised by Phase 14 E2E
Phase 11 regression: PASS — actually executed (10/10 unit tests pass)
Phase 12 regression: PASS — actually executed (13/13 unit tests pass)
Phase 13 regression: PASS — actually executed (16/16 unit tests pass)

---

## Architectural Position

```text
LLM Answer
    ↓
Validator
    ↓
PASS ────────────────→ Final Answer
    ↓
FAIL
    ↓
Self-Corrector (1 attempt, same LLM, same context + validation feedback)
    ↓
Re-validate corrected answer
    ↓
Final Answer (corrected or original)
```

## Files created
- `finance-rag/orchestration/self_correction.py`
- `scratch/test_self_correction.py`
- `scratch/test_phase14_e2e.py`

## Files modified
- `finance-rag/orchestration/query_orchestrator.py` (added SelfCorrector import, instantiation, and correction logic after validation)

## Database changes
- None

## Configuration changes
- Self-correction is always enabled when validator returns FAIL.
- Maximum correction attempts: 1 (hardcoded constant, easily configurable).
- Correction result is included in the orchestrator response under `self_correction` key.

## Known limitations
1. **Single attempt only**: The corrector makes exactly one re-prompting attempt. If the corrected answer still fails validation, it is returned as-is. Targeted retry with different strategies is Phase 15.
2. **Same model, same context**: The corrector does not use a different model, different temperature, or different context. It only adds validation feedback to the prompt. This is intentional — the corrector operates on the same information, just with awareness of what went wrong.
3. **UNCERTAIN not corrected**: By design, UNCERTAIN validation is not corrected because there is insufficient information to determine what is wrong. This is a deliberate architectural choice, not a bug.
4. **Evidence grounding false positives may persist**: The known currency-formatting heuristic limitation from Phase 13 means some corrected answers may still validate as UNCERTAIN even when numerically correct.

## Research Position
The self-corrector establishes a single-attempt, same-context correction loop that improves validation status when the LLM's original answer contains detectable errors (wrong numbers, invalid citations). It does not implement multi-attempt retry strategies or retrieval-level corrections, which remain future phases.
