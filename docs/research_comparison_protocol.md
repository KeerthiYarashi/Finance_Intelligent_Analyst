# Financial RAG research comparison — execution status and protocol

## Research target

The candidate contribution is evidence-validated financial memory admission and
reuse, coupled eventually with explicit evidence-coverage recovery. Its novelty
is not established by the framework name, graph database, dual memory, calculator
or validator individually. HiREC already implements complementary retrieval;
FinSage already incorporates conversational history and reference resolution.

Primary reproducible literature baseline: **HiREC**, Findings ACL 2025:
https://aclanthology.org/2025.findings-acl.855/

Official code and benchmark: https://github.com/JaeyoungChoe/LOFin-bench-HiREC

The released code describes document retrieval, passage retrieval and a single
curation inference combining filtering, answerability and complementary-query
generation. Its documented original setup includes local model/GPU components.
The user requires API LLM inference here. Any API substitution must therefore
be explicitly labeled an adaptation, with changes and budgets recorded; do not
present a generic hybrid baseline as a faithful HiREC reproduction.

Further literature comparisons: MultiFinRAG (arXiv:2506.20821), FinSage
(arXiv:2504.14493), FinCARDS (2026.findings-acl.1244), and Financial Evidence
Crowding (arXiv:2609.35782). Their published numbers are context, not scores from
our model/corpus. Ranking-only methods can be compared as ranking interventions
under the same generator, labeled accordingly. A multimodal method needs its
modalities available in a full-method comparison.

## Work completed

Update: a separately labeled HiREC API adaptation and matched Q1 pilot runner
are now implemented. See `hirec_api_adaptation.md` for deviations from the paper,
the preserved first-run regression, and quota controls. The full public benchmark
comparison and independent answer review remain outstanding.

- Preserved pre-admission-change code and historical traces; added conservative
  admission and direct-claim checks (see `memory_admission_audit.md`).
- Added request-local usage receipts for calculation planning, generation,
  answer correction, targeted retry, streaming and direct API CAG. Node-local
  ContextVars keep ledgers separate across LangGraph worker threads.
- Provider token usage is recorded, never inferred from character counts.
  Failed calls without usage make the full total unknown. Cached input is
  separately recorded when the provider reports it. SDK-internal retries may
  be invisible: receipts count instrumented logical attempts, not guaranteed
  transport requests. Partial streaming usage may also remain unknown.
- Added independent research metrics requiring external answer review and
  sufficient evidence-set annotations. Production validator PASS is not a gold
  judgment. Missing references, incomplete runs and unknown costs do not become
  successful/free answers. Recall is per-required-fact evidence coverage, MRR is
  the first relevant evidence hit; both differ from filename matching.
- Added compatibility checks for model, corpus, benchmark, temperature, context
  and call budgets, split and memory regime before paired report comparison.
  The confidence interval clusters by conversation to avoid counting dependent
  turns as independent examples.
- Snapshotted the official FinanceBench public reference files with URLs,
  SHA-256 hashes and ETags. The snapshot contains 150 questions covering 84
  reference documents and metadata for 361 documents. These are reference
  imports, not executed benchmark results or an ingested full corpus.
- Added an explicit direct-fact intent gate. A single reported financial lookup
  can bypass calculation planning; arithmetic and ambiguous intents retain the
  previous path. This is an efficiency improvement, not a novelty claim itself.

## Actual pilot result

The Q1 document execution was authorized in the conversation. Its first page
was checked locally against the pilot reference; this is AI-assisted source
checking, not independent human review. A real API run before/after the intent
gate used the same question, generator (`qwen/qwen3.8-27b`), selected evidence,
and identical returned answer: revenue **$77.7 billion**. Both runs passed the
production validator and did not abstain. No persistent conversation/company
memory or answer-cache writes were made by the pilot.

| Measured item | Before | After |
| --- | ---: | ---: |
| Instrumented model calls | 2 | 1 |
| Input tokens | 3,780 | 1,744 |
| Output tokens | 112 | 94 |
| Request latency | 8.6782 s | 8.3767 s |
| Standard list-price inference estimate | $0.003472 | $0.0017712 |

The estimate decreased by **48.99% for this one question**. Prices were checked
at https://console.groq.com/docs/models and saved in
`evaluation/research/prices_20261019.json`. These are estimated list-price model
costs, not invoices, and exclude ingestion, embeddings, infrastructure and review.
One sequential pair cannot establish an average latency/quality gain, statistical
significance, memory effectiveness, or superiority to any research paper.

Raw pair: `eval_artifacts/research_pilot_comparison_20261019.json`.
An earlier initialization attempt failed on network/DNS access before inference;
it must not be scored as an incorrect answer or a false abstention.

## Required next experiments

1. Freeze an isolated corpus with distractor access matched to the chosen
   public benchmark. The production 13-document corpus cannot stand in for the
   FinanceBench corpus. Ingesting only 84 answer documents changes retrieval
   difficulty relative to the shared public corpus and must be labeled.
2. Map original page/evidence annotations onto indexed evidence IDs; decompose
   multi-fact questions and review sufficient evidence alternatives. Keep
   imported expert answers intact and record corrections transparently.
3. Prepare separate multi-turn/document-update cases for memory admission,
   reuse and source changes. The existing static public sample does not by
   itself test long-term memory. Never insert reference answers into memory.
4. Implement the remaining general coverage-retrieval and reuse-invalidation
   mechanisms. Current stored source hashes are admission receipts, not complete
   invalidation propagation. Current prose parsing does not verify all tables.
5. Run hybrid, a clearly documented HiREC API adaptation, full proposed method,
   and component ablations. Separate fresh/cold memory from sequential memory;
   preserve turn order and reset state between systems/sequences. Apply identical
   resource caps and report preprocessing cost and per-request cost separately.
6. Independently review outputs, then score the same questions with the same
   evidence and answer rubric. Include all execution errors. Report regressions
   alongside repairs, and paired intervals rather than only mean gains.

Primary endpoint: correct **and evidence-supported** answers on answerable
questions. Additional endpoints: per-fact recall@k, complete coverage@k, MRR,
wrong-period/unit rates, incorrect admission and stale reuse, false abstentions,
unsupported answers, total input/output tokens, latency and cost per supported
correct answer. All rates need their denominators; unavailable measurements
remain null. No claim that every metric must improve is preregistered.

## Commands

```powershell
# Deterministic checks; no API calls
.\venv\Scripts\python.exe -m unittest scratch.test_research_evaluation

# Download only the official small public reference files
.\venv\Scripts\python.exe -m evaluation.research.prepare_financebench

# Live Q1 API pilot; fresh trace directory, no persistent memory writes
.\venv\Scripts\python.exe scratch/run_research_pilot.py --execute --limit 1
.\venv\Scripts\python.exe scratch/run_research_pilot.py --execute --limit 1 --force-calculation-plan

# Score a complete run using independently reviewed answers
.\venv\Scripts\python.exe -m evaluation.research.report --benchmark reviewed_benchmark.json --traces run_bundle.json --judgments judgments.json --prices evaluation/research/prices_20261019.json --publication --output fresh_report.json
```

The publication scorer is deliberately strict about review status. It does not
certify that an annotation is true merely because someone labels it reviewed.
Human review and corpus provenance remain part of the research responsibility.
The old `eval_artifacts/run_eval.py` runs its own legacy sequence; use actual
LangGraph state/output when evaluating the current production workflow.
