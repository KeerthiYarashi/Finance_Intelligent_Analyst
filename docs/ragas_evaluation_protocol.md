# RAGAS evaluation protocol

RAGAS supplements the matched financial QA study with automatic LLM-judge scores. It does not establish methodological novelty, independent human verification, or superiority over published systems.

## Data and configurations

Use the immutable responses in `eval_artifacts/research_studies/20261018T225157518299Z/live/`. The three configurations are V1 hybrid, V1 hybrid plus graph, and an explicitly adapted HiREC reference. All use the same 13-document development corpus and 20 historical questions. This is not a held-out test. Human-review events and original traces are preserved.

The evaluator receives the original question, actual final answer, complete saved source-chunk contents, and frozen proposed reference. It performs no retrieval or answer generation. Q13's reference wording and some alternative evidence mappings remain under review; automated reference-dependent scores are provisional. Changing a reference requires a new versioned evaluation, not silently replacing an old score.

## Automatic metrics

| Metric | Meaning | Scope |
|---|---|---|
| Faithfulness | Whether answer claims are supported by the supplied context | Score all outputs where RAGAS can extract claims; claim-free responses may be undefined |
| Factual correctness | Claim-level agreement with the reference | Answerable questions only; RAGAS score is not human exact-answer accuracy |
| Context recall | Whether reference claims are supported by supplied context | Answerable questions only; distinct from evidence-ID Recall@k |

Use RAGAS 0.3.3 in `.venv-ragas`, isolated from the running RAG environment. Default judge: Groq `openai/gpt-oss-120b` (low reasoning effort), temperature 0, selected explicitly and checked for availability. The generation study uses its original configured model. A different judge reduces direct same-model self-evaluation but does not remove provider/model-family bias or establish independence equivalent to human review.

Run sequentially with rate-limit handling and retain failed/undefined scores as null. Never turn parsing failures into zero or silently drop a failed system. Report scored/error/undefined denominators and compare matched question subsets while incomplete. Judge output receipts include model, actual tokens, prompt hash and JSON completion. Judge usage is separate from answer-generation tokens, latency and cost; no judge cost is invented when a price schedule is absent. Usage for failed requests without provider receipts is unknown.

## Execute

```powershell
# Prepare saved inputs only; no API calls.
.\venv\Scripts\python.exe scratch/run_ragas_study.py --study eval_artifacts/research_studies/20261018T225157518299Z

# Actual scoring, resumable per response and metric. Watch for newly saved answers.
.\.venv-ragas\Scripts\python.exe scratch/run_ragas_study.py --study eval_artifacts/research_studies/20261018T225157518299Z --execute --watch
```

Results: `ragas/manifest.json`, immutable per-response/per-metric JSON, and replaceable `ragas/summary.json` inside the study directory. The evaluator stops after 12 hours by default; already completed records are retained. A stopped/error record is not rerun silently. A changed runner/reference/model is refused in the same result directory.

## Research claim boundary

The contribution candidate is evidence-linked financial validation and memory admission, including checks against current source contents. Supporting component evidence is documented in `docs/three_measured_financial_protections.md`. The validator and memory gate share financial checks and constructed cases; they are not two independent research novelties. Source checks at admission do not establish automatic invalidation of previously stored memories. The main QA run disables memory reuse, so its RAGAS scores cannot prove a memory benefit.

Do not compare these scores directly with numbers reported by HiREC, FinSage or other papers under different corpora, generators, budgets or judges. Report an improvement only if the matched outputs support it.

## Primary references

- RAGAs: Automated Evaluation of Retrieval Augmented Generation, EACL 2024: https://aclanthology.org/2024.eacl-demo.16/
- RAGAS metric documentation: https://docs.ragas.io/en/latest/concepts/metrics/available_metrics/
- HiREC, 2025: https://arxiv.org/abs/2505.20368
- FinSage, 2025: https://arxiv.org/abs/2504.14493
