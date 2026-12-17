# Source-bound production upgrade

Implemented 2026-10-19. Workflow version: `v1-source-bound-2`.

## Enabled behavior

| Capability | Production behavior | Scope |
| --- | --- | --- |
| Financial memory admission | Existing independent admission checks verify metric, period, quantity, currency, scale and current source evidence before storage. | Explicit supported financial facts; validation PASS alone is insufficient. |
| Safe memory reads | Rehydrate evidence, enforce workspace/company scope, compare source hashes and recheck the stored fact before returning a record. | Revised, deleted, tampered and unverified legacy records are withheld, not deleted. This does not provide transactional graph-wide invalidation. |
| Source-bound calculations | Resolve each operand by evidence ID, metric and fiscal period; replace proposed rounded/transcribed inputs with unique source values; calculate using Decimal. | Supported explicit prose and fiscal-period markdown columns. Unsupported or conflicting inputs return INSUFFICIENT_INPUTS. |
| Exact table adapter | Invoke the FCF source-cell adapter for annual HTML evidence with explicit USD metadata, unique year/row cells and stated millions. | Narrow supported HTML format; it does not infer arbitrary PDF table structure. |
| Financial answer validation | Verify source-bound computed results at their displayed precision, rather than accepting a generic two-percent numerical discrepancy. Financial claims in conceptual answers also pass through validation. | This does not establish correctness of every natural-language claim. |
| Evidence recovery | For evidence/period failures, perform at most one additional internal retrieval round, up to four fiscal-period queries, then reselect context before regeneration. | No public web retrieval or benchmark reference answers. Existing correction/retry bounds remain. |
| Four-quarter comparisons | Expand “each/every/all four quarters” with an explicit fiscal year to four periods; supplement operating margin evidence with operating income and revenue. | Explicit fiscal-year queries. |
| Honest refusal flags | Detect long textual refusals and formatted insufficient-evidence openings. | A correct answer with an optional caveat is not automatically a refusal. |
| Cache version | Use `v7_source_bound_memory_and_calculation` to prevent reuse of older-policy cache entries. | Existing cache source checks remain; no cache/database deletion. |

Both synchronous and streaming API paths use the shared LangGraph. The checks use the existing generator without reflection-token training. They complement the cited papers; implementing them is not evidence of outperforming those systems.

## Measured component comparison

Artifact: `eval_artifacts/raw/production_source_binding/20261019T140053975394Z/report.json`.

| Constructed measurement | Preserved previous implementation | Revised implementation |
| --- | ---: | ---: |
| Stale stored records returned | 74 / 74 | 0 / 74 |
| Unchanged stored records retained | 37 / 37 | 37 / 37 |
| Exact results after deliberately rounding revenue operands | 0 / 12 | 6 / 12 |
| Guarded refusals in those operand cases | 0 / 12 | 6 / 12 |

The six refusals arise from passages mixing annual and quarterly information. Refusing ambiguity prevents an unsupported calculation but does not improve answer coverage. References for this operand audit use the reported prose precision, not higher-precision table gold.

The shared workflow calculation also repairs the published FCF example from rounded inputs to the exact source-cell result of USD 3,215.4 million. This is one published case, not a reproduced full-system comparison.

These tests use source snapshots and service adapters: no LLM calls or production memory writes. Record-return counts are not stale-answer counts. They do not measure final QA accuracy, cost, latency or independent human agreement.

Regression verification: 273 tests passed, including shared synchronous/streaming calculation execution.

## Reproduce

Run from the repository root:

```powershell
.\venv\Scripts\python.exe -m unittest scratch.test_source_bound_production scratch.test_operand_binding scratch.test_langgraph_workflow scratch.test_company_memory scratch.test_financial_memory_admission scratch.test_validator scratch.test_abstention
.\venv\Scripts\python.exe scratch/audit_production_source_binding.py
```

Restart the backend to load new source code. No source ingestion, Neo4j rebuild or memory deletion is required. Existing legacy memories can become eligible again only through the verified admission path.

## Evaluation boundary

The original study and its source snapshot remain preserved at `eval_artifacts/research_studies/20261018T225157518299Z/original_code_snapshot`. Do not resume that frozen study using revised production code or merge its results with this upgrade. Use a new study manifest and the same questions, source corpus and generation settings for the next matched QA comparison. Execution errors and quota waits must be reported separately; completing 60 saved records does not mean 60 successful responses.
