# Corrected Evaluation Report (v2)

## A. Phase Implementation Verification

- Phase 8 dense-only execution: **PASS** (calls `db.search_chunks()` directly, no BM25/RRF/CE)
- Phase 9 hybrid execution: **PASS** (Dense + BM25 + RRF, no CE)
- Phase 10 Cross-Encoder execution: **PASS** (Dense + BM25 + RRF + Cross-Encoder)
- Groq rate-limit errors: **0** (all 15 queries succeeded)

## B. Ground Truth Verification

| Question | Status | Detail |
|----------|--------|--------|
| q001 | **VERIFIED** | 4 evidence IDs confirmed in PostgreSQL, chunk mapping verified |
| q002 | **RETRIEVAL MISS** | `ev_2a231c41` exists (content: "Operating expenses grew 6%...") in `chk_5ba42e9f82351196`, but **no phase retrieved this chunk** |
| q003 | **VERIFIED** | 7 evidence IDs, chunk mapping verified |
| q004 | **VERIFIED** | 1 evidence ID, chunk mapping verified |
| q005 | **VERIFIED** | Unanswerable, no evidence IDs expected |

### q002 Ground Truth Detail

```text
ev_2a231c41 EXISTS in PostgreSQL
  document_id: msft_fy26_q2_investor
  element_type: text
  content: "Operating expenses grew 6% (up 5% CC) driven by R&D investments
            in compute capacity and Al talent as well as advertising spend"
  Containing chunk: chk_5ba42e9f82351196

Phase 9 ground_truth_in_candidate_pool: FALSE
```

**Conclusion:** q002 is a **genuine retrieval failure** — the benchmark is correct, but the retrieval system does not surface this specific chunk. The ground truth is NOT a labeling error.

## C. Phase Comparison (Retrieval)

| Metric | Phase 8 (Dense) | Phase 9 (Hybrid) | Phase 10 (Hybrid+CE) |
|--------|:-:|:-:|:-:|
| **Recall@1** | 0.25 | 0.50 | **0.75** |
| **Recall@5** | 0.50 | 0.50 | **0.75** |
| **Recall@10** | **0.75** | 0.50 | **0.75** |
| **MRR** | 0.41 | 0.50 | **0.75** |

## D. Phase Comparison (Answer Quality)

| Metric | Phase 8 | Phase 9 | Phase 10 |
|--------|:-:|:-:|:-:|
| Correct | 4 | 4 | 4 |
| Partial | 1 | 1 | 0 |
| Incorrect | 0 | 0 | 1 |
| NotEvaluated | 0 | 0 | 0 |

## E. Per-Question Detail

| Q | Phase | Status | R@1 | R@5 | R@10 | MRR | 1st Rank | Correct | GT in Pool | CE Effect |
|---|-------|--------|-----|-----|------|-----|----------|---------|------------|-----------|
| q001 | Phase 8 | SUCCESS | 0 | 0 | 1 | 0.14 | 7 | CORRECT | - | N/A |
| q001 | Phase 9 | SUCCESS | 1 | 1 | 1 | 1.00 | 1 | CORRECT | - | BASELINE |
| q001 | Phase 10 | SUCCESS | 1 | 1 | 1 | 1.00 | 1 | CORRECT | YES | CE_MAINTAINED |
| q002 | Phase 8 | SUCCESS | 0 | 0 | 0 | 0.00 | - | PARTIAL | - | N/A |
| q002 | Phase 9 | SUCCESS | 0 | 0 | 0 | 0.00 | - | PARTIAL | FALSE | BASELINE |
| q002 | Phase 10 | SUCCESS | 0 | 0 | 0 | 0.00 | - | INCORRECT | FALSE | GT_NOT_IN_POOL |
| q003 | Phase 8 | SUCCESS | 1 | 1 | 1 | 1.00 | 1 | CORRECT | - | N/A |
| q003 | Phase 9 | SUCCESS | 0 | 0 | 0 | 0.02 | 56 | CORRECT | - | BASELINE |
| q003 | Phase 10 | SUCCESS | **1** | **1** | **1** | **1.00** | **1** | CORRECT | YES | **CE_IMPROVED** |
| q004 | Phase 8 | SUCCESS | 0 | 1 | 1 | 0.50 | 2 | CORRECT | - | N/A |
| q004 | Phase 9 | SUCCESS | 1 | 1 | 1 | 1.00 | 1 | CORRECT | - | BASELINE |
| q004 | Phase 10 | SUCCESS | 1 | 1 | 1 | 1.00 | 1 | CORRECT | YES | CE_MAINTAINED |
| q005 | Phase 8 | SUCCESS | 0 | 0 | 0 | 0.00 | - | CORRECT | - | N/A |
| q005 | Phase 9 | SUCCESS | 0 | 0 | 0 | 0.00 | - | CORRECT | - | BASELINE |
| q005 | Phase 10 | SUCCESS | 0 | 0 | 0 | 0.00 | - | CORRECT | - | N/A |

## F. Key Research Finding: q003 Cross-Encoder Improvement

This is the most significant individual result in the pilot evaluation.

### Phase 9 (RRF only)

```
Rank  Chunk                     Ground Truth
  0   chk_b9143d619961b5bd      no
  1   chk_7a135a2eaeb4cd48      no
  2   chk_2013fdd8ad971787      no
  3   chk_c41d3357de75cfd4      no
  4   chk_8364132394537e75      no
  5   chk_cadf5075da1747ce      no
  6   chk_7131a2c0d8da7550      YES (ev_9efb0e31)    ← first relevant at rank 7
  7   chk_1ff055032ee6916b      no
  8   chk_846b1420fe38db0f      no
  9   chk_646ebf48e45dcc8c      no

MRR = 1/56 = 0.0179
```

(Note: MRR is calculated from flattened evidence IDs across chunks, so the first matching evidence ID appeared at position 56 in the flat list, not chunk rank 7.)

### Phase 10 (RRF → Cross-Encoder)

The Cross-Encoder promoted `chk_82e3d285349e024d` (which contains 6 ground-truth evidence IDs: `ev_5eddc808`, `ev_66e07489`, `ev_866f7e0f`, `ev_8ed8e9e0`, `ev_9d4f6c8e`, `ev_9ebbab0e`) from **RRF rank 11** to **CE rank 1** (CE score: 8.68).

```
Rank  Chunk                     CE Score   Ground Truth
  0   chk_82e3d285349e024d      8.68       YES (6 IDs) ← promoted from RRF rank 11
  1   chk_b9143d619961b5bd      7.80       no
  2   chk_2013fdd8ad971787      6.80       no
  3   chk_7a135a2eaeb4cd48      6.32       no
  4   chk_c41d3357de75cfd4      6.21       no
  5   chk_1ff055032ee6916b      5.81       no
  6   chk_c10e5e5e3a1e62bb      5.56       no
  7   chk_7131a2c0d8da7550      5.38       YES (1 ID)
  8   chk_7d51d94d0795d580      5.07       no
  9   chk_846b1420fe38db0f      4.51       no

MRR = 1.0
```

**Classification: CE_IMPROVED**

The Cross-Encoder promoted relevant evidence from outside the top-10 RRF results to rank 1, improving MRR from 0.018 to 1.0 — a 56× improvement in reciprocal rank for this question.

## G. Phase 8 Observations

Phase 8 (dense-only) actually performed well on some queries:
- q003: R@1=1, MRR=1.00 (dense retrieval found the relevant chunk at rank 1)
- q004: R@5=1, MRR=0.50 (relevant chunk at rank 2)
- q001: R@10=1, MRR=0.14 (relevant chunk at rank 7)

This suggests dense retrieval alone can surface relevant evidence, but not always at the top ranks. The hybrid approach (Phase 9) and Cross-Encoder (Phase 10) progressively improve ranking quality.

However, Phase 9 actually has *lower* Recall@10 than Phase 8 (0.50 vs 0.75). This is because RRF with `rrf_top_k=10` limits the output to 10 fused results, which may discard dense results that were relevant but not highly ranked by BM25.

## H. Citation Correctness

NOT EVALUATED

## I. Evaluation Integrity

- Hardcoded metrics: **NO**
- Mocked metrics: **NO**
- Cache contamination: **NO** (semantic cache not implemented, only an extension point)
- Memory contamination: **NO** (conversation memory not implemented)
- Result duplication: **NO** (phases execute independently with different retrieval paths)

## J. Metric Definitions

- **Recall@K**: 1 if any expected evidence ID appears in the evidence IDs of the top K retrieved chunks (flattened), else 0
- **MRR**: 1/position of first matching evidence ID in the flattened evidence ID list (0 if none)
- **Answer Correctness**: Deterministic keyword matching (NOT semantic evaluation)
- **NOT_EVALUATED**: Groq error prevented answer generation

## K. Limitations

- **Benchmark size: 5 questions (pilot only, NOT publication-quality)**
- One question change = 20 percentage point shift in aggregate metrics
- Answer correctness is keyword-based, not semantic
- Citation correctness is not evaluated
- q002 is a genuine retrieval miss across all phases (ground truth chunk not retrieved)
- Phase 8 Recall@10 > Phase 9 Recall@10 may be an artifact of RRF top_k limiting

## L. Scientific Status

**SCIENTIFICALLY VALID PILOT**

All 15 queries (5 questions × 3 phases) executed successfully with zero Groq errors. All metrics are calculated from persisted raw retrieval data. No fabrication detected.

However, this is a **5-question pilot**, not a publication-quality evaluation. The next step is to expand to 30-50 questions after reviewing these results.
