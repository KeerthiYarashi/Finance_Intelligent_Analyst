# Matched 20-question development study

Study directory: `eval_artifacts/research_studies/20261018T225157518299Z/`.

## Purpose and scope

Run the actual shared LangGraph V1 workflow with and without graph assistance,
and the independently implemented HiREC API adaptation, under matched resources.
This study uses the original 20 local questions and all 13 indexed documents.
Those questions have been used during development: this is **not a held-out
test**, a faithful HiREC reproduction, or a public-benchmark superiority claim.

The source snapshot includes documents, raw evidence, retrieval chunks, stored
embedding vectors, available graph fact/evidence paths and original PDF hashes.
Live dense retrieval and graph queries are checked against the snapshot.
Lexical/document evidence uses the frozen snapshot. Production company memory,
conversation persistence and semantic answer caching are disabled. This cold
study does not establish long-term memory effectiveness.

## Common settings

- Provider/model: configured Groq API, `qwen/qwen3.8-27b`, temperature zero.
- Final context: at most eight complete chunks and 10,000 formatted characters.
  Chunks are skipped whole if necessary; rows are not silently truncated.
- Maximum eight logical model calls per answer; generation ceiling 1,024 tokens.
  Algorithm-specific rewrite, calculation and curation calls use smaller caps.
- Dense and BM25 candidates: 15 each, RRF 15; CE and MMR disabled for both V1 arms.
- Three arms: hybrid V1, hybrid+graph V1, HiREC API adaptation.
- Rotate arm order by question. No tuning or rescoring rules chosen from new
  outputs. Requests, failed calls and abstentions are retained.
- Shared conservative quota pacing: estimates govern scheduling only. Provider
  receipts govern reported token usage and price-schedule cost estimates.
  Both observed wall latency and latency excluding explicit quota waits are
  retained. Neither excludes ordinary retrieval or model service time.
- This local evaluation does not measure ingestion, infrastructure, human review,
  model loading or document-index setup cost. They are not represented as zero.

Graph traversal is the only intended difference between the two V1 arms.
Company memory and answer-cache behavior are disabled in both. The common
comparison supplement can retrieve additional internal chunks even without
graph assistance; graph hits need not produce an incremental benefit.

## Reference audit and human review

The legacy labels are preserved beside proposed source-backed references.
Material source-audit findings:

- Q12: Q4 release page 2 reports Windows OEM/Devices revenue **decreased 7%**,
  contradicting the legacy **increased 6%**. The original PDF was rendered and
  visually checked, not only matched through indexed text.
- Q16: annual report page 7 has $0.83 dividends and record dates, including
  November 21, 2024. It is answerable in the 13-document corpus.
- Q19: the metric and period are underspecified. Proposed rubric accepts a
  clarification or an explicitly stated revenue/latest-quarter assumption;
  its proposed answerability treatment needs human adjudication.
- Q06: proposed margins use exact quarter-specific GAAP table values, not the
  prior-year column or rounded headline values.

The local page at `http://127.0.0.1:8877/` shows source evidence, original PDFs
and required-fact mappings. The human reviewer explicitly accepts or flags each
reference and enters their own name. Outputs use randomized per-question labels;
system names, cost, timing and validator labels are hidden. Correctness, support,
wrong period and wrong unit are separate required judgments. Reviews are saved
as append-only events. The blinding key is separate from the review interface.

Project-author human review is disclosed as such; it is not falsely described
as external expert certification or inter-annotator agreement. The agent does
not enter human approval labels. Publication-mode export refuses incomplete
reviews. Proposals/reviews cannot be changed silently in the frozen study.
The project reviewer has prior exposure to this pipeline and some pilot
outcomes. Q01 V1 execution/abstention status was discussed in chat before its
answer review. The interface hides system identifiers, but the study must not
claim a fully naive or perfectly blinded reviewer.

## Measurements and interpretation

Candidate Recall@10 and MRR use the ordered pre-selector candidates. Graph
evidence is appended after the initial hybrid candidates; therefore candidate
Recall@10 can remain unchanged even if final context improves. Final-context
required-fact coverage is measured separately. Both depend on the completeness
and correctness of human-reviewed sufficient-evidence alternatives; unannotated
valid support can otherwise be missed, especially for broad qualitative answers.

Supported correct answers, false abstentions, wrong periods/units and unsupported
answers require the human judgments. Missing judgments remain unknown. Memory
admission/reuse rates remain unknown because this cold experiment does not test
memory. A changed answer is not automatically an improvement.

The local retrieval-only audit completed all 20 questions: graph assistance
provided additional chunks for 11 questions and changed selected context for
eight. Those are candidate/context effects, not answer accuracy scores or
novelty proof. All 298 regression tests passed before the API run.

## Commands

```powershell
# Human review service: local-only, allowlisted PDFs
.\venv\Scripts\python.exe scratch/serve_research_review.py --study eval_artifacts/research_studies/20261018T225157518299Z

# Full API run; requires approval for all 13 documents
.\venv\Scripts\python.exe scratch/run_matched_study.py --study eval_artifacts/research_studies/20261018T225157518299Z --execute

# Resume only with identical code/settings; completed records are not overwritten
.\venv\Scripts\python.exe scratch/run_matched_study.py --study eval_artifacts/research_studies/20261018T225157518299Z --execute --resume

# Provisional reports leave unknown human quality metrics null
.\venv\Scripts\python.exe scratch/score_matched_study.py --study eval_artifacts/research_studies/20261018T225157518299Z

# Refuses until all 20 references and 60 blinded answer judgments are reviewed
.\venv\Scripts\python.exe scratch/score_matched_study.py --study eval_artifacts/research_studies/20261018T225157518299Z --publication
```

The original Q1-only document-transfer consent did not cover this broader API
run. Automatic approval review blocked the initial execution before any call.
The user subsequently explicitly allowed the full 13-document API evaluation.

A bounded local completion worker waits for this one study's execution and
review dependencies. It generates provisional reports after execution and a
human-reviewed export only after the required real reviews exist. It makes no
API calls, invents no judgments and publishes nothing outside the workspace.
`completion_status.json` records current progress and the saved report location.
