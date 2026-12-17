# HiREC API adaptation and matched pilot

This is an independently implemented **API adaptation**, not the authors'
released trained system and not a reproduction of published HiREC results.
Algorithm reference: Choe et al., *Hierarchical Retrieval with Evidence Curation
for Open-Domain Financial Question Answering on Standardized Documents*,
Findings ACL 2025, sections 4.1–4.3 and Algorithm 1:
https://aclanthology.org/2025.findings-acl.855/
The implementation was checked against arXiv:2505.20368v3. Its prompts are
independently written; no third-party implementation was copied.

## Implemented stages

1. Build a document index from first-page excerpts and existing local embeddings.
2. Transform the question into a focused retrieval query with the API LLM.
3. Rank document vectors, then retrieve hybrid passages within selected documents.
4. In one curation call, filter passages, assess answerability and request a
   complementary query when evidence is missing.
5. Retrieve additional passages and merge them with retained evidence, for at
   most three curation rounds. On exhaustion, generate using the last retrieval
   plus retained evidence, following the paper's loop structure.
6. Generate through the same grounded answer gateway used by V1.

Invalid curation JSON or out-of-range source numbers are execution errors,
not fabricated answers or silent fallback to another retrieval method. Explicit
document scope and frozen-corpus identity/content are checked. Complete chunks
are packed within a character budget rather than split through financial rows.

## Differences from the original paper

| Original component | Adaptation |
| --- | --- |
| LLM-generated cover summaries | Truncated first-page excerpts; no LLM-summary preprocessing cost |
| Document candidate retrieval and cross-encoder reranking | Cosine ranking with the existing embedding model; no document cross-encoder |
| Financial-table-trained passage cross-encoder | Existing dense + BM25 hybrid retriever |
| Paper's PoT/CoT generation | Shared grounded API generator; no generated-code execution |
| Published model, temperature, chunking and large LOFin corpus | Recorded local pilot settings and one explicitly named document |
| Paper prompts | Independently written concise transformation and strict JSON curation prompts |

Consequently, a win over this adaptation is not a win over the original trained
HiREC system. Missing trained components can affect accuracy and cost in either
direction. The adaptation remains useful as a controlled curation comparator.

## Matched pilot controls

`scratch/run_hirec_comparison.py` compares two Q1 lookups using the previously
approved Q1 press release only. The adaptation and V1 share the API provider,
generator model, temperature, eligible source corpus, maximum four final source
chunks, 16,000 formatted-evidence-character cap, and eight logical-model-call
cap. Individual transformation/curation calls may consume different output
budgets within the common maximum of 400 completion tokens. Usage records
actual consumption. SDK retries are disabled; explicit gateway retries are
counted. Budgets survive bound model instances used by planning/recovery.

Persistent memory and answer caching are disabled. This does not evaluate the
new memory contribution. A one-document named-file pilot also does not test
large-corpus document discovery, multi-document evidence recovery or held-out
generalization. `expected_quantity_present` is a diagnostic, not answer accuracy:
for example, a correct exact table value can differ from a rounded press-release
headline. Independent output review is still required by the publication scorer.

Execution order alternates by question. Every system request is spaced by up to
60 seconds to isolate the account's token-per-minute quota; these deliberate
idle intervals are outside request latency. Document-index setup time is recorded
separately. List-price cost excludes indexing/hosting and is unknown when failed
calls have unreported usage. Full benchmark reporting must include preprocessing
cost and distinguish cold/warm regimes.

## Preserved first run and discovered regression

`eval_artifacts/raw/hirec_comparison/20261018T192021771572Z/` preserves the first
two-question execution. Both systems answered revenue. The adaptation returned
the exact operating-income table value, while V1 abstained: the stricter validator
failed to recognize a shared table-unit header and the consistency of an exact
table value with a rounded narrative amount. Rate-limit retries also made some
costs unknown. These results must not be hidden or scored as proof of superiority.

The general regression fix reads explicit Markdown table unit headers, excludes
per-share columns from magnitude multipliers, and recognizes inline `(in millions)`
annotations. An exact metric-column table value can be consistent with a
same-period narrative amount at its displayed decimal precision. Wrong metric
columns and prior-period values remain rejected by regression tests. This is
not a general fiscal table-column parser: table-only period ambiguity remains,
and persistent-memory admission still does not trust unverified table periods.

The pilot was then rerun into a fresh directory, with per-request quota pacing.
The runner saves code/corpus/question hashes, raw answers, evidence, curation
rounds, usage receipts, errors and costs. These are development pilot results,
not a locked held-out study.

## Completed paced development pilot

Raw run: `eval_artifacts/raw/hirec_comparison/20261018T192454341480Z/`.
`summary.json` contains per-question measurements; `analysis.json` aggregates
them. Both systems returned answers for revenue and operating income. The
adaptation returned exact operating income of $37,961 million; V1 returned that
value and its rounded $38.0 billion representation. The quantity-presence flag
is false for the adaptation's operating-income answer because the pilot's
display reference was rounded; that flag must not be used to mark it incorrect.

| Measurement, two questions | V1 | HiREC API adaptation |
| --- | ---: | ---: |
| Model calls, total | 2 | 6 |
| Input tokens, total | 4,124 | 11,251 |
| Output tokens, total | 243 | 536 |
| Mean request latency | 8.1721 s | 3.7573 s |
| Mean standard list-price inference estimate | $0.0021356 | $0.0055724 |
| Total standard list-price inference estimate | $0.0042712 | $0.0111448 |

All four requests finished without reported model errors. Costs were 61.68%
lower for V1 in this tiny development sample, while the adaptation had lower
latency. Neither statistical significance nor general accuracy superiority is
established. Memory and cache were disabled. There are no human-reviewed
accuracy, faithfulness or complete-coverage scores from this run.

The final regression suite passed 264 tests, including new tests for the
adaptation, scope restrictions, bounded calls, missing-evidence retrieval,
invalid curation, explicit table units, rounding, wrong metric columns and
prior-period values. The 331 pre-existing historical trace hashes were checked
and remained unchanged.

## Commands

A subsequent connection-handling investigation and matched rerun are documented
in `docs/neo4j_connection_latency.md`. Neo4j was unavailable during that
investigation; the rerun therefore does not evaluate active graph retrieval.

```powershell
.\venv\Scripts\python.exe -m unittest scratch.test_hirec_adaptation scratch.test_financial_memory_admission
.\venv\Scripts\python.exe scratch/run_hirec_comparison.py
.\venv\Scripts\python.exe scratch/run_hirec_comparison.py --execute --limit 2
```

The command without `--execute` checks the local source and creates a manifest;
it sends no evidence to an API. Executed runs always create new directories.
