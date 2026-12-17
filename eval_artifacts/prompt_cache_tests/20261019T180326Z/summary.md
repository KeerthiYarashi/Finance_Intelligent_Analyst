# GPT-OSS 20B prompt-cache probe

Two identical Q01 generation requests used the latest Qwen run's retrieved evidence. The production model and ongoing Qwen evaluation were not changed.

| Measurement | Request 1 | Request 2 |
|---|---:|---:|
| Input tokens | 2,746 | 2,746 |
| Output tokens (including reasoning) | 276 | 366 |
| Wall latency | 1.011 s | 0.994 s |
| Standard-price API estimate | $0.00028875 | $0.00031575 |
| Provider cached-token count | Not reported | Not reported |
| Automated required-fact check | Correct | Correct |

Both answers state Q4 FY2026 revenue of $90.0 billion. This automated score does not certify citations: request 1 uses line-style citations although supplied evidence is SOURCE blocks; request 2 emits cumbersome evidence-ID citations. Citation formatting needs validation before a production model switch.

## Interpretation

The API returned `prompt_tokens_details: null` in both receipts. Cache hits, cache-adjusted cost and cache savings remain unknown. Faster prompt processing on the second request is not proof of caching. Standard token prices are $0.075/million input and $0.30/million output; cache-eligible input uses the documented 50% discount only when supported by usage receipts.

This is a one-question generation smoke test, not a six-configuration or full 20-question RAG comparison. It excludes retrieval, correction and memory costs. First request is not guaranteed cold, because provider cache state cannot be reset. Qwen and GPT-OSS output budgets differ; their saved prices must not be presented as a controlled end-to-end cost reduction.

Sources: https://console.groq.com/docs/model/openai/gpt-oss-20b and https://console.groq.com/docs/prompt-caching

Full usage receipts and answers: report.json. Exact prompt: prompt.txt.
