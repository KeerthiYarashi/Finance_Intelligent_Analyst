# Live answer-cache cost experiment

Production SemanticCache policy, isolated in-process storage, live source revalidation. Three development questions (Q01, Q03, Q07), each repeated twice. All generation calls use the recorded Qwen model and standard-price schedule.

| Measurement | Cold | Warm repeats |
|---|---:|---:|
| Responses | 3 | 6 |
| Mean input tokens | 5045.67 | 0.00 |
| Mean output tokens | 148.00 | 0.00 |
| Mean LLM API cost USD | 0.00462853 | 0.00000000 |
| Mean wall latency seconds | 83.248 | 0.580 |
| Automated fact-correct responses | 3/3 | 6/6 |

Cache hits: 6/6. Repeat answers unchanged: 6/6. Constructed stale-source controls rejected: 3/3.

Observed repeat-request LLM input/output token and API inference cost reduction: 100%. This applies only to the six exact repeats in this experiment. It is not a production-traffic or provider prompt-cache saving estimate.

- Three development questions, repeated exactly; not representative production traffic.
- Cache storage is isolated in-process, not PostgreSQL; latency is not a production database-cache benchmark.
- Cost is standard-price LLM API inference only, excluding embeddings, storage, hosting and evaluator calls.
- Source-change controls are constructed. Correctness uses the provisional automated fact scorer.
- This measures validated answer reuse, not provider prompt-cache discounts.

Wall latency includes explicit API quota waits. Embedding, storage and server costs remain outside the API estimate. This is a mechanism demonstration, not superiority over published systems.

Full receipts: eval_artifacts\cache_cost_comparison\20261020T095445Z\report.json