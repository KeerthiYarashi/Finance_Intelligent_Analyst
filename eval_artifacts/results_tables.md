# Final Evaluation Results: V0 vs V1 Fixed Pipeline

**Execution:** Three fresh V1 no-cross-encoder runs completed successfully, with 20/20 traces per run. Source traces: `eval_artifacts/raw/v1_no_ce/run_1`, `run_2`, and `run_3`.

**Fair-comparison note:** The original V0 baseline above was run on the restricted four-document press-release corpus. The apples-to-apples corpus comparison requested by the user is the fresh V0 rerun on the same 13-document corpus as V1, stored in `eval_artifacts/raw/v0_full_13docs`.

## Answer Quality (run 1; identical counts across all runs)

| Metric | V0 baseline | V1 fixed | Delta |
|---|---:|---:|---:|
| Correct | 12 (60.0%) | 4 (20.0%) | -8 |
| Incorrect | 0 | 2 | +2 |
| Correct abstention | 3 | 2 | -1 |
| False abstention | 5 | 12 | +7 |
| Answer coverage | 70.6% | 35.3% | -35.3% |
| Precision among answered | 100.0% | 66.7% | -33.3% |

## Relaxed Retrieval with Equivalent Sources

| Metric | V0 baseline | V1 fixed | Delta |
|---|---:|---:|---:|
| Recall@1 | 0.3529 | 0.5294 | +0.1765 |
| Recall@5 | 1.0000 | 0.8235 | -0.1765 |
| Recall@10 | 1.0000 | 0.8824 | -0.1176 |
| Recall@20 | 1.0000 | 0.9412 | -0.0588 |
| MRR | 0.6324 | 0.6388 | +0.0065 |

## Latency

| Metric | V0 baseline | V1 fixed average across 3 runs |
|---|---:|---:|
| Mean | 11.08s | 21.97s |
| Median | 10.99s | 21.52s |
| P95 | 19.06s | 42.42s |

## Fair 13-Document Corpus Comparison

| Metric | V0 full corpus | V1 fixed average across 3 runs | Delta |
|---|---:|---:|---:|
| Correct | 2 (10.0%) | 4 (20.0%) | +2 |
| Incorrect | 2 | 2 | 0 |
| Correct abstention | 3 | 2 | -1 |
| False abstention | 13 | 12 | -1 |
| Answer coverage | 23.5% | 35.3% | +11.8% |
| Precision among answered | 50.0% | 66.7% | +16.7% |
| Relaxed Recall@1 | 0.0000 | 0.5294 | +0.5294 |
| Relaxed Recall@5 | 0.5882 | 0.8235 | +0.2353 |
| Relaxed Recall@10 | 0.8235 | 0.8824 | +0.0588 |
| Relaxed Recall@20 | 0.9412 | 0.9412 | +0.0000 |
| Relaxed MRR | 0.2518 | 0.6388 | +0.3871 |
| Mean latency | 50.51s | 21.97s | -28.54s |
