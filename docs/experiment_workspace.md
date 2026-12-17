# Financial RAG experiment workspace

Open `http://127.0.0.1:8877/workspace` after starting the existing local review server. The original dashboard links to it through **All experiments**. The review page and its saved decisions are preserved.

The default comparison shows V0 (13 documents) plus five stages: Hybrid + CE, Hybrid without CE, Hybrid + Graph before fixes, revised Hybrid + Graph, and the latest source-verification/recovery version. The latest version remains unevaluated. Repeated runs are hidden, selecting run_1 where available rather than selecting the highest score. Other artifacts remain stored.

The workspace discovers saved question-trace batches under `eval_artifacts/raw` and matched manifests under `eval_artifacts/research_studies`. Explicit `run_1`, `run_2`, etc. folders take precedence over mutable root copies. Runs have stable opaque identifiers; the browser cannot request an arbitrary filesystem path.

Features:

- Answer-quality and efficiency comparison with correct counts, false abstentions, coverage, precision, wall/service latency, input/output tokens, API cost and execution errors.
- Strict/relaxed document Hit Rate@1/5/10/20 and document MRR from the existing historical scorer.
- Separate fact-level recall, MRR and complete coverage for matched experiments, with available RAGAS judge results.
- Per-run/per-question inspector with recorded model/settings, answer, source passages, candidates, stage timing and usage receipts.
- Visible textual-refusal/abstention-flag mismatches without altering saved traces.
- Comparison CSV, catalog JSON, full-run JSON and individual-response JSON downloads.
- Feedback persisted separately in `eval_artifacts/workspace_feedback`; it does not become a human accuracy label.
- Responsive desktop/tablet/mobile layout; large tables scroll within their panels.

Provider, model, temperature, output limit, dense/BM25/hybrid candidate limits, cross encoder, context budget and pipeline version are shown only when recorded. Historical settings that were not saved remain **Not recorded**. Controls inspect completed runs; changing them does not launch a new billable experiment. Context limits stored in characters are labeled in characters, not presented as token counts.

Historical scores are recalculated from actual traces and the current `gold_facts.json`. They may differ from earlier pasted summaries. The earlier CE corpus inconsistency remains flagged. Historical document metrics must not be ranked directly against matched fact metrics. Usage/cost averages remain unavailable if any response lacks the required receipts. Saved execution errors are distinct from successful answers; saved records alone do not imply an active worker.

Verification:

```powershell
.\venv\Scripts\python.exe -m unittest scratch.test_experiment_workspace scratch.test_research_evaluation scratch.test_matched_study scratch.test_ragas_study
```

Browser checks are in `scratch/check_experiment_workspace.cjs`, using the bundled Playwright package and installed Chrome. They exercise desktop/mobile/tablet layouts, filtering, matching modes, CSV/JSON downloads, feedback persistence and same-origin rejection. The temporary test feedback is removed after its contents are verified.

Start the server:

The inspector includes measured indexed chunks, initial dense/sparse/fused counts,
retrieval latency in milliseconds, and per-stage milliseconds. Historical values
are not reconstructed from present-day settings. Current retests are started with
`venv/Scripts/python.exe scratch/run_latest_workspace.py`; each gets a new folder,
code/corpus hashes, API usage receipts and explicit quota wait timing. The current
retest uses the frozen 13-document corpus, graph retrieval, no CE, and cold memory.
It is a development retest, not an exact rerun of historical code. Database or API
errors stop the batch and remain error records, not answer scores.

Expandable component results read the latest `three_claim_audit` and
`production_source_binding` reports. These constructed tests do not establish
published-system superiority, warm-memory QA accuracy or cost savings.

```powershell
.\venv\Scripts\python.exe scratch/serve_research_review.py --study eval_artifacts/research_studies/20261018T225157518299Z
```
