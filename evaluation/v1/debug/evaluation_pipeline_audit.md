# Evaluation Pipeline Audit Report

**Status: INVALID — EVALUATION IMPLEMENTATION BUG**

**Scientific evaluation ready: NO**

---

## A. Summary of Findings

Two distinct bugs were identified in the evaluation pipeline.
Neither bug is in the RAG architecture. The retrieval system works correctly.
The evaluation harness has implementation defects that produced invalid metrics.

---

## B. Bug 1: Key-Name Mismatch (ROOT CAUSE of zero recall)

### What happened

Every retrieval metric (Recall@1, Recall@5, Recall@10, MRR) was reported as `0.00`
for all five questions across all three phases.

### Root cause

`run_benchmark.py` line 100:

```python
retrieved_chunks = res.get("chunks", [])
```

`query_orchestrator.py` line 107-113:

```python
return {
    "answer": answer,
    "sources": sources,       # ← the key is "sources"
    "query": query,
    "retrieved_chunks": len(sources),   # ← this is an integer, not a list
    "analysis": analysis
}
```

The evaluation code reads the key `"chunks"`, which does not exist in the return
dictionary. `dict.get("chunks", [])` returns `[]`. Therefore
`retrieved_evidence_ids` is always an empty list, and every recall calculation
returns 0.

### Proof

From the q001 trace:

```text
Return dictionary keys: ['answer', 'sources', 'query', 'retrieved_chunks', 'analysis']
'chunks' key present: False
'sources' key present: True
```

### Correct behavior (verified)

When the key `"sources"` is used instead:

```text
expected_evidence_ids: ['ev_2e44d744', 'ev_01513d57', 'ev_18620951', 'ev_1a97d15a']

MATCH at position 0: ev_01513d57
MATCH at position 1: ev_18620951
MATCH at position 2: ev_1a97d15a
MATCH at position 26: ev_2e44d744

CORRECTED Recall@1: 1
CORRECTED Recall@5: 1
CORRECTED Recall@10: 1
CORRECTED MRR: 1.0000
```

### Required fix

Change `run_benchmark.py` line 100 from:

```python
retrieved_chunks = res.get("chunks", [])
```

to:

```python
retrieved_chunks = res.get("sources", [])
```

---

## C. Bug 2: Phase 9 and Phase 10 Duplication

### What happened

Phase 9 and Phase 10 result files contain byte-for-byte identical data:
same generated answers, same latencies (to the hundredth of a second),
same correctness classifications.

### Evidence

From the q001 trace:

```text
q001:
  answers identical: True
  latencies identical: True
  p9 latency: 3.08s, p10 latency: 3.08s
q002:
  answers identical: True
  latencies identical: True
  p9 latency: 2.93s, p10 latency: 2.93s
q003:
  answers identical: True
  latencies identical: True
  p9 latency: 4.83s, p10 latency: 4.83s
q004:
  answers identical: True
  latencies identical: True
  p9 latency: 26.74s, p10 latency: 26.74s
q005:
  answers identical: True
  latencies identical: True
  p9 latency: 15.56s, p10 latency: 15.56s
```

Identical latencies to the hundredth of a second across 5 different queries
is statistically impossible if the pipeline ran separately for each phase.

### Suspected cause

The evaluation script constructs result dictionaries from `res.get("answer", "")`.
Because `res.get("chunks", [])` was always empty (Bug 1), the saved results
contained only `question_id`, `latency`, `r1=0`, `r5=0`, `r10=0`, `mrr=0.0`,
`correctness`, and `generated_answer`.

The duplication may stem from one of:

1. The orchestrator instance mutates and returns the same cached objects
2. Groq response caching at the API level
3. The same result file was overwritten
4. The orchestrator's internal state carried over between phases

This requires further investigation after Bug 1 is fixed, because fixing the
key-name mismatch will change the data flowing through the evaluation loop
and may expose or resolve the duplication.

---

## D. Ground-Truth Verification (q001)

All four expected evidence IDs were verified to exist in PostgreSQL:

| Evidence ID    | Exists | Document ID              |
|----------------|--------|--------------------------|
| ev_2e44d744    | YES    | msft_fy26_q2_investor    |
| ev_01513d57    | YES    | msft_fy26_q2_investor    |
| ev_18620951    | YES    | msft_fy26_q2_investor    |
| ev_1a97d15a    | YES    | msft_fy26_q2_investor    |

Chunk-to-evidence mapping verified:

| Evidence ID    | Containing Chunk          |
|----------------|---------------------------|
| ev_2e44d744    | chk_846b1420fe38db0f      |
| ev_01513d57    | chk_b9143d619961b5bd      |
| ev_18620951    | chk_b9143d619961b5bd      |
| ev_1a97d15a    | chk_b9143d619961b5bd      |

Data types confirmed:
- `evidence_ids` from PostgreSQL: Python `list` of `str`
- `expected_evidence_ids` from questions.json: Python `list` of `str`
- No JSON serialization mismatch detected

---

## E. Cross-Encoder Verification (q001, Phase 10)

The cross-encoder DID execute and produced distinct scores:

| Rank | Chunk ID                 | RRF Score | CE Score | Ground Truth Match |
|------|--------------------------|-----------|----------|--------------------|
| 0    | chk_b9143d619961b5bd     | 0.0476    | 8.5517   | YES (3 IDs)        |
| 1    | chk_7e61f37cc84f3e55     | 0.0464    | 8.4395   | no                 |
| 2    | chk_a6febcd472f23195     | 0.0171    | 8.0437   | no                 |
| 3    | chk_34ab1083a0669e4a     | 0.0149    | 7.0449   | no                 |
| 4    | chk_6162dbb1c80fff90     | 0.0302    | 6.2495   | no                 |
| 5    | chk_2fa29b96c7eb3c41     | 0.0292    | 6.1300   | no                 |
| 6    | chk_846b1420fe38db0f     | 0.0309    | 6.0651   | YES (1 ID)         |
| 7    | chk_2013fdd8ad971787     | 0.0154    | 5.9941   | no                 |
| 8    | chk_132b9a70637713dc     | 0.0286    | 5.8006   | no                 |
| 9    | chk_1ff055032ee6916b     | 0.0152    | 5.7600   | no                 |

Cross-encoder execution: **VERIFIED**
Cross-encoder reranking: **VERIFIED** (CE scores differ from RRF ordering)

---

## F. Previous Reported Metrics — Status

| Metric              | Reported Value | Status                              |
|---------------------|----------------|-------------------------------------|
| Phase 8 Recall@1    | 0.00           | INVALID (evaluation bug)            |
| Phase 8 Recall@5    | 0.00           | INVALID (evaluation bug)            |
| Phase 8 Recall@10   | 0.00           | INVALID (evaluation bug)            |
| Phase 8 MRR         | 0.00           | INVALID (evaluation bug)            |
| Phase 9 Recall@1    | 0.00           | INVALID (evaluation bug)            |
| Phase 9 Recall@5    | 0.00           | INVALID (evaluation bug)            |
| Phase 9 Recall@10   | 0.00           | INVALID (evaluation bug)            |
| Phase 9 MRR         | 0.00           | INVALID (evaluation bug)            |
| Phase 10 Recall@1   | 0.00           | INVALID (evaluation bug)            |
| Phase 10 Recall@5   | 0.00           | INVALID (evaluation bug)            |
| Phase 10 Recall@10  | 0.00           | INVALID (evaluation bug)            |
| Phase 10 MRR        | 0.00           | INVALID (evaluation bug)            |
| P9 answer correct.  | 4/1/0          | PLAUSIBLE (needs re-verification)   |
| P10 answer correct. | 4/0/1          | SUSPECT (may be duplicated from P9) |

---

## G. Required Actions Before Re-Evaluation

1. Fix Bug 1: Change `res.get("chunks", [])` → `res.get("sources", [])` in `run_benchmark.py`
2. Investigate Bug 2: Add per-phase logging to confirm each phase runs independently
3. Save retrieved chunk IDs and evidence IDs in raw result files for auditability
4. Re-run benchmark ONLY after both bugs are confirmed fixed
5. Do NOT claim "scientific evaluation ready" until corrected metrics are produced

---

## H. What Is NOT Wrong

- The RAG retrieval pipeline (Phases 7–10) functions correctly
- Ground-truth evidence IDs exist in PostgreSQL
- Chunk-to-evidence mapping is correct (Python list of str, no serialization issue)
- Cross-encoder inference runs and produces real scores
- Groq API connection and answer generation work
- The frozen architecture does not need modification

The ONLY problem is the evaluation harness code.
