# Standardized Experimental Evaluation Results (Protocol v2)

## Table 3: Overall Performance Comparison (Protocol v2 Standardized Rubric on Identical 4-Doc Corpus)

| Metric Category | V0 Baseline (4-doc Corpus) | V1 System (4-doc Corpus, Grounded Hybrid) | Difference (V1 - V0) |
| :--- | :--- | :--- | :--- |
| **Total Queries** | 20 (17 ans, 3 unans) | 20 (17 ans, 3 unans) | 0 |
| **Correct Answers** | 8 / 20 (40.0%) | 9 / 20 (45.0%) | +1 (+1/20) |
| **Partially Correct** | 3 / 20 (15.0%) | 2 / 20 (10.0%) | -1 (-1/20) |
| **Incorrect Answers** | 1 / 20 (5.0%) | 0 / 20 (0.0%) | -1 (-1/20) |
| **Correct Abstentions** | 3 / 20 (15.0%) | 3 / 20 (15.0%) | +0 (+0/20) |
| **False Abstentions** | 5 / 20 (25.0%) | 6 / 20 (30.0%) | +1 (+1/20) |
| **Numerical Accuracy** ($n=6$) | 3 C / 0 P / 3 I | 3 C / 0 P / 3 I | +0 C |
| **Temporal Correctness** ($n=14$) | 10 / 14 (71.4%) | 7 / 14 (50.0%) | -3 / 14 |
| **Citations — Fully Correct** ($n=17$) | 12 / 17 (70.6%) | 13 / 17 (76.5%) | +1 / 17 |
| **Citations — Partially Correct** | 3 / 17 (17.6%) | 4 / 17 (23.5%) | +1 / 17 |
| **Citations — Incorrect** | 2 / 17 (11.8%) | 0 / 17 (0.0%) | -2 / 17 |

## Table 4: Retrieval and Ranking Performance (Strict vs. Relaxed Side by Side)

| Retrieval Metric | V0 (Strict) | V0 (Relaxed) | V1 (Strict) | V1 (Relaxed Content-Verified) |
| :--- | :--- | :--- | :--- | :--- |
| **Recall@1** | 0.4706 (8/17) | 0.4706 (8/17) | 0.5294 (9/17) | 0.5294 (9/17) |
| **Recall@5** | 1.0000 (17/17) | 1.0000 (17/17) | 1.0000 (17/17) | 1.0000 (17/17) |
| **Recall@10** | 1.0000 (17/17) | 1.0000 (17/17) | 1.0000 (17/17) | 1.0000 (17/17) |
| **Recall@20** | 1.0000 (17/17) | 1.0000 (17/17) | 1.0000 (17/17) | 1.0000 (17/17) |
| **MRR** | 0.7157 | 0.7157 | 0.6676 | 0.6676 |

## Table 6: Latency Profiles Before and After Context Expansion Batching

| Stage | V0 Baseline (Mean) | V1 Prior to Optimization | V1 After Batch Caching Fix (4-Doc Measured) |
| :--- | :--- | :--- | :--- |
| **Retrieval Stage** | ~0.03s | 2.20s | 2.00s |
| **Reranking Stage** | 2.40s | 0.86s | 1.09s |
| **Context Expansion** | N/A | 15.93s (N+1 unbatched round-trips) | **0.58s (mean) / 0.00s (warm cache)** |
| **Generation Stage** | 8.00s | 1.25s | 21.47s |
| **Validation Stage** | N/A | 0.05s | 0.96s |
| **Total Mean Latency** | 11.08s | 20.29s | **26.10s** |

## Table 7: Run-to-Run Variance (V1 across 3 Repeated Executions)

| Metric | Run 1 | Run 2 | Run 3 | Mean ± Std |
| :--- | :--- | :--- | :--- | :--- |
| **Recall@1 (Strict)** | 0.5294 | 0.5294 | 0.5294 | 0.5294 ± 0.0000 |
| **Recall@10 (Strict)** | 1.0000 | 1.0000 | 1.0000 | 1.0000 ± 0.0000 |
| **MRR (Strict)** | 0.6676 | 0.6676 | 0.6676 | 0.6676 ± 0.0000 |
| **Correct Answers** | 9/20 | 9/20 | 9/20 | 9.00 ± 0.00 |
| **Partial Answers** | 2/20 | 2/20 | 2/20 | 2.00 ± 0.00 |
| **False Abstentions** | 6/20 | 6/20 | 6/20 | 6.00 ± 0.00 |
