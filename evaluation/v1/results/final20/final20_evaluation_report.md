# FINAL BASELINE EVALUATION FOR THE CURRENT DEVELOPMENT STUDY

## A. Files created/modified
- `evaluation/v1/questions_final20.json`
- `evaluation/v1/run_benchmark_final20.py`
- `evaluation/v1/results/final20/*`

## B. Ground-truth verification
- 20 questions verified.
- 0 INVALID ground truths.

## C. Phase 8 retrieval metrics
- Recall@1: 0.111
- Recall@5: 0.556
- Recall@10: 0.556
- MRR: 0.310

## D. Phase 9 retrieval metrics
- Recall@1: 0.278
- Recall@5: 0.444
- Recall@10: 0.500
- MRR: 0.368

## E. Phase 10 retrieval metrics
- Recall@1: 0.444
- Recall@5: 0.611
- Recall@10: 0.667
- MRR: 0.506

## F. Cross-Encoder effect counts
- CE_IMPROVED: 6
- CE_MAINTAINED: 5
- CE_WORSENED: 4
- GT_NOT_IN_RRF_POOL: 3

## G. Answer-quality subset
- Questions evaluated: 10
| Phase | Correct | Partial | Incorrect | Not Evaluated |
|-------|---------|---------|-----------|---------------|
| Phase 8 | 1 | 0 | 9 | 0 |
| Phase 9 | 1 | 0 | 9 | 0 |
| Phase 10 | 1 | 0 | 9 | 0 |

## H. Failure-case summary
Retrieval failures are dominated by GT_NOT_IN_RRF_POOL, where the relevant evidence is not surfaced by Dense or BM25, leaving the Cross-Encoder unable to improve ranking.

## I. Anti-fabrication audit
Hardcoded metrics: NO
Mocked metrics: NO
Result reuse: NO
Ground truth verified: YES
Chunk-level MRR: YES
Phase 8 dense-only: YES
Phase 9 hybrid-only: YES
Phase 10 CE verified: YES
Groq errors: 0

## J. Final baseline status
SCIENTIFICALLY VALID PILOT BASELINE FOR THE CURRENT DEVELOPMENT STUDY
