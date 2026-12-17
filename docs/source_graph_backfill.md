# Evidence-linked quarterly graph backfill

## Root cause

The existing `GraphBuilder` projects documents/evidence plus saved company
memory. It does not extract financial facts from document evidence itself.
The live application scope had 2,987 evidence nodes but just three linked
financial facts. A large evidence graph therefore did not imply useful coverage
of metric/period lookup paths.

## Implemented change

`graph/source_fact_backfill.py` extracts conservative direct monetary statements
from source evidence, without calling an LLM or changing PostgreSQL company
memory. Each appended `FinancialFact:SourceFinancialFact` stores normalized
metric, fiscal quarter, value, currency, unit, exact quote, source content hash
and extraction policy. It links to both value evidence (`SUPPORTED_BY`) and the
positioned period heading (`PERIOD_SUPPORTED_BY`).

The extractor requires a matching fiscal quarter in document identity and a
positioned heading. It retains annual section scope across page boundaries.
This prevents full-year revenue found inside a Q4 release from becoming a Q4
fact. Missing layout, ambiguous/non-GAAP amounts, forecasts, conflicting periods,
unrecognized metric predicates and unverified tables are skipped. Known accented
OCR variants are folded only for ambiguity detection; original quotes remain
unchanged. This is bounded parsing, not complete financial understanding.

The CLI runs a read-only preview by default. Applying uses one atomic Neo4j
transaction, requires existing scoped company/document/evidence links, and
aborts if any expected link is missing. It appends stable, source-specific IDs
with `MERGE`; existing fact nodes are not overwritten. Full before/after graph
snapshots are saved and original node/edge content is compared. An immediate
repeat verifies idempotence.

The source value and period-heading text are re-read from PostgreSQL before
commit and during the separate audit. This does not implement continuous source
revision monitoring or invalidation of old facts. Future changed-source runs
need review; receipt hashes alone do not make old facts safe indefinitely.

## Completed live verification

Artifacts: `eval_artifacts/raw/source_graph_backfill/20261018T204741825585Z/`.

| Check | Observed result |
| --- | ---: |
| Source documents inspected | 13 |
| Nonempty raw evidence records inspected | 2,814 |
| Source-linked fact nodes added | 37 |
| Relationships added | 111 |
| Pre-existing nodes/relationships changed | 0 |
| Repeat append | No additional changes |
| Fact receipts rechecked against source | 37/37 |
| Value evidence mapped to retrieval chunks | 37/37 |
| Unique indexed chunks reached | 28 |
| Metric/quarter reachability cases, top 20 | 35/35 |

The receipt audit verifies stored values and provenance against indexed source
text and confirms graph retriever reachability. It is not independent financial
accuracy review, Recall@k/MRR scoring, or proof of better end-to-end answers.
The annual document and ambiguous/table-only statements do not receive guessed
quarterly facts. Twelve quarterly documents supplied accepted statements.

The regression suite passed 290 tests, including same-page quarter/full-year
scope, explicit unit normalization, segment exclusion, duplicate identities,
missing links, unavailable Neo4j and both LangGraph response modes. All 331
historical benchmark trace hashes remained unchanged.

## Contribution tracing

The shared workflow now records graph/company-memory evidence IDs, hydrated
chunk counts and candidates added. It also counts final sources sharing graph
evidence. A graph hit already present in hybrid candidates is not automatically
a new candidate or a causal answer-quality gain.

## Commands

```powershell
.\venv\Scripts\python.exe scratch/backfill_source_graph.py
.\venv\Scripts\python.exe scratch/backfill_source_graph.py --apply
.\venv\Scripts\python.exe scratch/audit_source_graph.py eval_artifacts/raw/source_graph_backfill/20261018T204741825585Z
```

The audit output is created exclusively; use a new artifact location rather
than overwriting an earlier audit. This is an explicit maintenance command,
not an automatic upload-time graph update.

An additional local retrieval/context diagnostic for the user's original
Q3–Q4 revenue/cloud question returned 15 hybrid candidates, 14 graph candidates
and four selected chunks. All four source-bound level facts (total revenue and
Microsoft Cloud revenue for each quarter) were present by exact evidence ID.
`comparison_context_audit.json` retains the selected passages. This check made
no LLM calls and did not independently score cloud growth rates or the final
generated answer. The existing comparison supplement also contributed to this
context; the result is not a graph-only causal improvement claim.

The root `.env` now has the verified Neo4j credentials. The redundant partial
`finance-rag/.env` created during connection troubleshooting was removed after
its two settings were verified in the root file, restoring API/database dotenv
discovery. No database password was reset and no secret values are in receipts.

## Completed end-to-end Q1 pilot after backfill

Raw traces: `eval_artifacts/raw/hirec_comparison/20261018T205044075524Z/`.
`post_backfill_comparison.json` checks shared model/corpus/question/budget
settings and retains comparisons with both earlier runs.

| Two-question measurement | Current V1 | HiREC API adaptation |
| --- | ---: | ---: |
| Mean request latency | 5.0546 s | 3.7571 s |
| Model calls, total | 2 | 6 |
| Input tokens, total | 4,124 | 11,251 |
| Output tokens, total | 243 | 536 |
| Total list-price inference estimate | $0.0042712 | $0.0111448 |
| Reported errors / abstentions | 0 / 0 | 0 / 0 |

Both V1 answers were identical to the earlier pilot answers. For each question,
the live graph returned one evidence ID; it was rehydrated and appeared in one
final source. Both passages were already hybrid candidates, so the graph added
zero new candidates in these two cases. These traces establish that graph
retrieval was exercised, not an answer-quality gain caused by graph evidence.

V1's mean latency was 38.15% below the original unavailable-graph pilot's
8.1721 seconds, after both connection handling and service/configuration recovery.
This is an observed development-run difference, not a controlled attribution
to the fact backfill. Inference cost remained 61.68% below this adaptation in
the small sample, while the adaptation was still faster. No human-reviewed
accuracy score or superiority over the published HiREC system is established.
The full held-out financial RAG benchmark remains outstanding.

An earlier new-run attempt in `20261018T204950684141Z/` failed during environment
initialization, before model calls. It was preserved as an execution error and
was not scored as an incorrect answer or abstention.
