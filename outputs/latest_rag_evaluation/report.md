# Latest financial RAG evaluation

Measurements from saved traces. Answer scores use the current automated legacy fact scorer and remain provisional; validator PASS is not an independent correctness judgment.

| Measurement | Observed result |
|---|---:|
| Saved responses | 20/20 |
| Status | Historical · provisional |
| Automated fact-correct answers | 16 |
| False abstentions | 0 |
| Answer coverage | 100.0% |
| Answer precision | 94.1% |
| Mean elapsed latency including quota waits (s) | 44.48649235999947 |
| Mean processing latency excluding recorded quota waits (s) | 2.0005423599995993 |
| Usage-complete responses | 20/20 |
| Confirmed input tokens | 59175 |
| Confirmed output tokens | 3330 |
| Confirmed successful-call API estimate (USD) | 0.06066 |
| indexed_chunks | 782 |
| dense_count | None |
| bm25_count | None |
| hybrid_count | None |
| candidate_count | 16.15 |
| selected_count | 7.05 |
| final_count | 5.75 |
| retrieval_latency_ms | 754.2940139770508 |

## Per-question execution and usage

| Question | Execution | Input tokens | Output tokens | API estimate USD | Retrieval ms |
|---|---|---:|---:|---:|---:|
| Q01 | Saved | 0 | 0 | 0.0 | 725.4979610443115 |
| Q02 | Saved | 0 | 0 | 0.0 | 951.6448974609375 |
| Q03 | Saved | 6312 | 210 | 0.0058896 | 589.4069671630859 |
| Q04 | Saved | 0 | 0 | 0.0 | 596.3954925537109 |
| Q05 | Saved | 6226 | 176 | 0.0056848 | 602.3197174072266 |
| Q06 | Saved | 0 | 0 | 0.0 | 615.6661510467529 |
| Q07 | Saved | 5778 | 135 | 0.0051624 | 597.2983837127686 |
| Q08 | Saved | 0 | 0 | 0.0 | 609.0373992919922 |
| Q09 | Saved | 0 | 0 | 0.0 | 513.7960910797119 |
| Q10 | Saved | 2632 | 535 | 0.0042456 | 1734.5845699310303 |
| Q11 | Saved | 4928 | 418 | 0.0056144 | 543.7500476837158 |
| Q12 | Saved | 6140 | 155 | 0.005532 | 758.0552101135254 |
| Q13 | Saved | 2355 | 274 | 0.00298 | 776.5812873840332 |
| Q14 | Saved | 2397 | 400 | 0.0035176 | 564.9287700653076 |
| Q15 | Saved | 9820 | 447 | 0.009644 | 1416.9535636901855 |
| Q16 | Saved | 2799 | 167 | 0.0029072 | 1133.3472728729248 |
| Q17 | Saved | 4434 | 95 | 0.0039272 | 827.4085521697998 |
| Q18 | Saved | 0 | 0 | 0.0 | 0 |
| Q19 | Saved | 5354 | 318 | 0.0055552 | 723.4523296356201 |
| Q20 | Saved | 0 | 0 | 0.0 | 805.755615234375 |

## Remaining measurement limits

- Historical rows cannot recover token receipts, indexed counts or separate dense/sparse counts that were not recorded. Fresh runs must be reported as new measurements.
- Every saved response has a complete generation-usage ledger; deterministic answers made zero generation API calls.
- Preserved earlier attempts, if any, remain in attempt_history; their charges are not silently assigned to the new run.
- This is a development benchmark, not a held-out publication benchmark.
- Document Hit Rate and document MRR do not establish exact required-fact coverage or answer faithfulness.
- Statement tools inspect original table/caption chunks separately from the LLM context budget. Per-answer tool receipts retain exact cells, periods and source hashes.
- Q12 percentage normalization and Q16 answerability have documented rubric issues; the legacy scorer remains unchanged. See outputs/benchmark_label_review.md.
- The separately user-reported Antigravity latency is not substituted into this instrumented run.
- Constructed validation/admission and stale-memory tests are component evidence, not superiority over HiREC, FinSage, CRAG, Self-RAG or Zep.
- The GPT-OSS cache probe did not report cached tokens; prompt-cache savings remain unconfirmed.
