# Finance Intelligent Analyst

## Research presentation content

Prepared for 21 October 2026. Suggested main presentation: slides 1–21, approximately 15–18 minutes. Slides 22–23 are backup material. This is a slide-content document, not a PPTX file. Replace author, guide and institution placeholders before presenting.

## Slide 1 — Title

**Finance Intelligent Analyst: Financial Question Answering with Source Verification and Exact Arithmetic**

Research prototype using retrieval-augmented generation

Presented by: [Name / team]

Guide: [Guide name] · [Department and institution]

Speaker note: The contribution concerns financial evidence verification and controlled reuse within a RAG application. Dense retrieval, BM25, graph databases and LangGraph are enabling technologies, not inventions of this project.

## Slide 2 — Abstract

Financial question answering requires accurate association of numerical values with their metrics, fiscal periods and units. We develop a retrieval-augmented system combining dense and lexical retrieval, optional graph evidence, bounded recovery, and explicit financial verification. For supported statement patterns, a deterministic tool binds original table cells to fiscal periods, performs Decimal arithmetic and retains provenance receipts. Financial memory gates verify evidence before storage and reuse, while a source-checked answer cache supports repeated requests. On a supplied development corpus of 13 documents and 782 chunks, the latest 20-question run scores 16 of 17 answerable questions correct, with 100% answer coverage and 94.1% answer precision under the provisional automated scorer. A separate six-repeat cache experiment avoids all generation tokens on cache hits. These results demonstrate bounded prototype behavior. Broader generalization requires independently reviewed references and held-out evaluation.

Speaker note: Explain that 100% coverage means the system attempted every answerable question. It does not mean every answer was correct. The corpus documents are supplied inputs, not independently authenticated public filings.

## Slide 3 — Introduction

- Financial reports distribute evidence across narrative passages and numerical tables.
- Similar wording recurs across fiscal quarters and annual reports.
- A relevant passage can still contain the wrong period, unit or reporting basis.
- RAG provides document evidence, but financial answers require checks after retrieval.

Example: An annual revenue value cannot answer a question asking for quarterly revenue, even when both appear in the same filing.

## Slide 4 — Problem statement and objectives

**Problem statement:** How can a financial RAG application produce traceable answers while limiting numerical mistakes, unsupported memory storage and repeated inference cost?

- Bind financial quantities to their requested metric, period, currency and scale.
- Use original source cells for supported calculations.
- Recover missing evidence within bounded retrieval and generation budgets.
- Verify facts before persistent storage and on supported memory reads.
- Record per-question usage, cost, latency and provenance.

Research questions: Does the revised workflow reduce false abstentions? Do explicit gates reject controlled financial corruptions? Can checked answer reuse avoid repeated generation calls?

## Slide 5 — Literature survey

| Work | Main approach | Relationship to this project |
|---|---|---|
| HiREC, 2025 [1] | Hierarchical document/passage retrieval, evidence curation and complementary queries | Motivates stronger numerical checks after evidence retrieval |
| FinSage, 2025 [2] | Multimodal processing, sparse–dense retrieval and specialized reranking | Provides retrieval context for our additional financial verification boundary |
| CRAG, 2024 [3] | Retrieval assessment and corrective retrieval actions | Informs bounded evidence recovery, extended here with financial claim checks |
| Self-RAG, ICLR 2024 [4] | Trained reflection tokens for retrieval and generation critique | Our programmatic checks operate around an existing generator |
| Zep, 2025 [5] | Temporal graph memory and changing-fact handling | Motivates explicit financial admission and current-source verification |

Slide footnote: These are related methods and design boundaries. We do not report reproduced head-to-head superiority over these systems.

Sources: [1] https://arxiv.org/abs/2505.20368; [2] https://arxiv.org/abs/2504.14493; [3] https://arxiv.org/abs/2401.15884; [4] https://arxiv.org/abs/2310.11511; [5] https://arxiv.org/abs/2501.13956.

## Slide 6 — Research gap and proposed contribution

**Gap addressed:** Relevant evidence, a plausible answer and permission to persist a financial fact are separate decisions.

- Retrieval scores do not certify a numerical claim.
- Arithmetic can fail when operands lose source precision or fiscal context.
- A stored fact can become unsupported after its source changes.
- The proposed system adds explicit checks at calculation, answer validation and memory boundaries.

Speaker note: Describe this as an implemented verification contract with bounded experimental evidence. A universal first-of-its-kind novelty claim has not been established.

## Slide 7 — Methodology: system block diagram

Use the following architecture as an editable block diagram in PowerPoint.

```mermaid
flowchart LR
    D[Supplied financial documents] --> I[Extraction, chunking and metadata]
    I --> V[Dense index]
    I --> B[BM25 index]
    I --> G[Optional graph evidence]
    Q[User question] --> A[Company scope and query analysis]
    A --> R[Hybrid retrieval and evidence selection]
    V --> R
    B --> R
    G --> R
    R --> T[Supported statement tool]
    R --> L[Grounded LLM generation]
    T --> F[Financial validation]
    L --> F
    F --> O[Cited answer or abstention]
    F --> M[Independent memory admission gate]
    M --> P[Persistent company memory]
    P --> S[Source verification on memory reads]
    S --> R
    O --> C[Checked answer cache]
    C --> A
```

Slide annotation: The deployed architecture supports optional components. The latest benchmark uses cold memory, no answer-cache reuse and no cross-encoder reranking.

Speaker note: The cache loop represents future repeated requests. An actual cache hit returns only after source checks. Persistent-memory writes are disabled in the main evaluation. This is an architectural view, not a literal node-for-node execution graph.

## Slide 8 — Methodology: processing workflow

1. Extract document text and tables, preserving company, fiscal-period and source metadata.
2. Analyze the question and establish company and period scope.
3. Retrieve dense and BM25 candidates and combine evidence, with graph evidence where enabled.
4. Select a bounded context and route supported statement questions to deterministic tools.
5. Generate other answers through the configured Groq model.
6. Validate numerical values, period associations and source support.
7. Recover evidence within the retry budget or abstain.
8. Return citations and telemetry. Apply separate gates for memory and cache reuse.

Speaker note: The statement tool can read up to four complete statements and captions separately from the generator context. This additional access must be disclosed in comparisons.

## Slide 9 — Methodology: query flowchart

```mermaid
flowchart TD
    Q[Question] --> S{Company scope valid?}
    S -- No --> X[Scope refusal]
    S -- Yes --> C{Enabled cache has a source-verified match?}
    C -- Yes --> H[Return checked cached answer]
    C -- No --> R[Retrieve and select evidence]
    R --> T{Supported unambiguous statement pattern?}
    T -- Yes --> E[Read source cells and calculate]
    E --> V{Receipt re-verification passes?}
    V -- Yes --> O[Return cited tool answer]
    V -- No --> Z[Abstain]
    T -- No --> L[Generate grounded answer]
    L --> F{Financial validation passes?}
    F -- Yes --> O
    F -- No --> B{Recovery budget available?}
    B -- Yes --> U[Retrieve missing evidence and retry]
    U --> L
    B -- No --> Z
    O --> M[Separate persistence eligibility checks]
```

Speaker note: Unsupported or ambiguous statement patterns fall back to ordinary generation. A failed re-verification of an actual tool result abstains. Cache reuse is disabled in the main benchmark and evaluated separately.

## Slide 10 — Source-cell binding and exact arithmetic

- Identify the requested metric and explicit fiscal period.
- Resolve the source row, duration column and unit caption.
- Distinguish three-month quarterly columns from twelve-month annual columns.
- Preserve original operands and use Decimal arithmetic.
- Reconstruct and verify the answer from evidence before returning it.

Example operation:

**Operating margin (%) = operating income ÷ total revenue × 100**

Receipt: metric, period, exact operands, unit, source identifiers and content hashes.

Speaker note: Current supported statement patterns include total revenue, net income, operating margins and four-quarter net-income comparisons. Missing units, conflicting values and unsupported reporting-basis requests fall back or abstain. The narrow HTML free-cash-flow adapter is a separate component with its own format requirements.

## Slide 11 — Financial validation and memory safety

Candidate fact:

**Company + metric + fiscal period + value + currency + scale + evidence**

- Validate numerical direction and metric–period association.
- Rehydrate evidence from the current scoped source store before admission.
- Store supported eligible facts with provenance receipts.
- Recheck source hashes and supported financial facts on memory reads.
- Withhold stale, deleted-source, tampered or unverified legacy records.

Speaker note: This admission gate conservatively supports explicit single financial facts. A correct complex answer may still be ineligible for storage. Read filtering does not establish transaction-safe updates or automatic invalidation across an entire graph.

## Slide 12 — Novelty and engineering contributions

**Proposed contribution: a financial verification contract integrated into a RAG workflow**

- Source-cell binding preserves financial operands and fiscal context.
- Deterministic tools handle supported numerical questions without generation calls.
- Independent admission checks prevent a validation flag from being the sole storage criterion.
- Current-source checks constrain supported memory and cache reuse.
- Per-response receipts expose answer method, usage and measured latency.

Speaker note: The integration and measured boundary behavior are our project contributions. Hybrid retrieval, graph retrieval, Decimal arithmetic and caching already exist. The study does not prove that their combination is globally novel or superior to published systems.

## Slide 13 — Experimental setup

| Setting | Main evaluation |
|---|---|
| Corpus | 13 supplied financial documents, 782 indexed chunks |
| Benchmark | 20 development questions, including 17 labelled answerable |
| Generator | Groq, recorded model `qwen/qwen3.8-27b`, temperature 0 |
| Workflow | Latest V1 with source verification, statement tools and bounded recovery |
| Cross-encoder | Disabled in the latest run |
| Memory and answer cache | Disabled for reuse during the main benchmark |
| Usage accounting | Complete ledgers for 20/20 responses |
| Scoring | Existing automated legacy scorer, provisional references |

Speaker note: Seven responses use the verified statement tool. Twelve use model generation. One is a company-scope refusal. Zero generation tokens for a tool answer does not mean zero computation. Corpus and source authenticity have not been independently established.

## Slide 14 — Answer evaluation

| Configuration | Correct / 17 | False abstentions | Coverage | Answer precision |
|---|---:|---:|---:|---:|
| V0, 13 documents | 3 | 13 | 23.5% | 75.0% |
| Historical V1, hybrid + CE* | 4 | 11 | 35.3% | 66.7% |
| V1, hybrid without CE | 4 | 12 | 29.4% | 80.0% |
| V1, hybrid + graph before fixes | 3 | 13 | 23.5% | 75.0% |
| V1-R, hybrid + graph without CE | 10 | 5 | 70.6% | 83.3% |
| **Latest V1** | **16** | **0** | **100.0%** | **94.1%** |

Slide footnote: Development history under the current automated scorer. *Historical CE has corpus/trace inconsistencies. Earlier stages are not a fully controlled component ablation. Two reference/scorer issues remain under review.

Speaker note: Coverage is answers attempted / 17 answerable questions. Precision is correct / attempted on answerable questions. Latest scores 16/17 = 94.1%. It does not score 100% accuracy. The three questions labelled unanswerable are outside this denominator. Do not combine historical retrieval snapshots with these answer scores as if all use one unchanged original scoring export.

## Slide 15 — Retrieval evaluation

| Configuration | Recall@1* | Recall@5* | Recall@10* | Recall@20* | MRR |
|---|---:|---:|---:|---:|---:|
| V0 | 0.0% | 58.8% | 82.4% | 94.1% | 0.252 |
| Historical V1, hybrid + CE** | 29.4% | 76.5% | 94.1% | 100% | 0.519 |
| V1, hybrid without CE | 52.9% | 82.4% | 88.2% | 94.1% | 0.639 |
| V1, hybrid + graph before fixes | 47.1% | 94.1% | 100% | 100% | 0.674 |
| V1-R, hybrid + graph without CE | 58.8% | 88.2% | 100% | 100% | 0.713 |
| **Latest V1** | **58.8%** | **100%** | **100%** | **100%** | **0.747** |

Slide footnote: *Retained dashboard label. These are relaxed source-match success rates across 17 answerable questions, not multi-evidence fact recall. Earlier rows preserve the supplied historical snapshot. Latest uses the completed run. **Exclude historical CE from controlled conclusions. Tool source-table reads are outside these ranked-candidate metrics.

Speaker note: Define the actual formula: mean of whether at least one accepted source appears in the first K candidates. Conventional recall instead measures the fraction of all relevant items retrieved. These coincide only in special cases such as one relevant item per query. MRR measures the first accepted source's reciprocal rank. A relevant document at rank 5 does not prove that every required numerical fact reached the generator.

## Slide 16 — Latency, token usage and API cost

**Latest completed run**

| Measurement | Result |
|---|---:|
| Mean retrieval latency | 754.29 ms |
| Mean elapsed answer latency, including quota waits | 44.49 s |
| Mean processing excluding recorded quota waits | 2.00 s |
| Mean input tokens per response | 2,958.75 |
| Mean output tokens per response | 166.50 |
| Mean estimated generation API cost | USD 0.003033 |
| Total input / output tokens | 59,175 / 3,330 |
| Total estimated generation API cost | USD 0.06066 |

Slide footnote: Complete usage for all 20 responses. Means include zero-call tool answers. Recorded list-price inference estimate excludes embeddings, infrastructure and evaluator calls. Processing time excludes recorded waits only, not every possible provider delay.

Speaker note: The previous Latest saved run had 170.78 s mean elapsed latency. The new run has 44.49 s, but quota conditions, key and implementation changed together. This is an observed retest difference, not an isolated optimization effect. Do not replace measured elapsed latency with the separate user-reported 21 s or present 2.00 s as unrestricted deployment latency.

## Slide 17 — Cache experiment

| Measurement | Cold requests | Warm exact repeats |
|---|---:|---:|
| Responses | 3 | 6 |
| Mean input tokens | 5,045.67 | 0 |
| Mean output tokens | 148 | 0 |
| Mean generation API cost | USD 0.004629 | USD 0 |
| Mean elapsed latency | 83.25 s | 0.58 s |

- All six repeats hit the cache and retained the original answer text.
- All three constructed stale-source controls rejected reuse.
- Observed generation-token and inference-cost reduction: 100% on these six repeats.

Slide footnote: Separate small development experiment with isolated in-process cache storage and live source checks. Measures answer reuse, not provider prompt-cache discounts or production-wide savings. It predates the latest statement-tool run.

Speaker note: Prompt caching still calls the provider and may discount repeated prompt prefixes. Our measured answer cache returns a checked saved answer without a generation call. The separate GPT-OSS probe supplied no cached-token evidence, so provider prompt-cache savings remain unconfirmed.

## Slide 18 — Component verification results

| Constructed component test | Observed protective behavior |
|---|---|
| Corrupted financial candidates | Validation and admission each rejected 143/143 |
| Supported financial candidates | Both boundaries accepted 69/69 |
| Revised/deleted sources at admission | Rejected 74/74, retained 37/37 unchanged controls |
| Stale stored-record fixtures on reads | Returned 0/74 stale records, retained 37/37 unchanged controls |

Slide footnote: Financial mutations derive from 37 programmatically bound facts. Validation and admission share parsing utilities and use the same cases. These are correlated constructed tests, not independent natural questions or production memory-lifecycle trials.

Speaker note: The separate exact-cell adapter corrects one documented published FCF case to USD 3,215.4 million under verified input access. This single case does not reproduce or outperform HiREC as a full system. The latest statement reader is a separate, broader income-statement component.

## Slide 19 — Limitations and future work

**Current limits**

- Small single-company development benchmark with provisional references.
- Q12 percentage normalization and Q16 answerability require adjudication.
- Supported table formats, units and financial fact patterns remain bounded.
- Historical configurations have provenance and comparability limits.

**Next evaluation**

- Human-reviewed, held-out questions across multiple companies.
- Matched ablations for graph retrieval, statement tools, validation and cache.
- Citation accuracy, faithfulness and required-fact context recall.
- Persistent warm-memory tests with source updates and concurrent changes.
- Repeated latency trials separating quota waits from processing.

Speaker note: Do not rescore only Latest after fixing a reference. Version the rubric and rescore every applicable configuration. The architecture's added table access should be controlled or separately disclosed in future comparisons.

## Slide 20 — Conclusion

- The prototype combines financial retrieval with explicit evidence and arithmetic checks.
- Supported statement tools preserve source values and avoid unnecessary generation calls.
- Latest V1 scores 16/17 answerable questions correct with zero false abstentions under the provisional scorer.
- Separate component tests demonstrate bounded checks against corrupted and stale facts.
- Checked answer reuse avoids generation cost for the exact repeats tested.

**Closing statement:** The main contribution is an auditable financial verification workflow, supported by development experiments and ready for broader controlled evaluation.

## Slide 21 — References

1. Choe, J., Kim, J., and Jung, W. Hierarchical Retrieval with Evidence Curation for Open-Domain Financial Question Answering on Standardized Documents. Findings of ACL, 2025. https://aclanthology.org/2025.findings-acl.855/
2. Wang, X., et al. FinSage: A Multi-aspect RAG System for Financial Filings Question Answering. 2025. https://arxiv.org/abs/2504.14493
3. Yan, S.-Q., et al. Corrective Retrieval Augmented Generation. 2024. https://arxiv.org/abs/2401.15884
4. Asai, A., et al. Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection. ICLR 2024, preprint 2023. https://arxiv.org/abs/2310.11511
5. Rasmussen, P., et al. Zep: A Temporal Knowledge Graph Architecture for Agent Memory. 2025. https://arxiv.org/abs/2501.13956

Project measurements: latest run `eval_artifacts/raw/latest_optimized_retest/20261020T132341Z`; cache report `eval_artifacts/cache_cost_comparison/20261020T095445Z/report.json`; component report `eval_artifacts/raw/three_claim_audit/20261019T080514401106Z/report.json`; read/operand report `eval_artifacts/raw/production_source_binding/20261019T140053975394Z/report.json`.

## Backup slide 22 — Demonstration sequence

1. Open the experiment workspace and show the completed 20/20 run.
2. Show the latest answer and retrieval tables with their definitions.
3. Inspect Q06 for the four-quarter operating-margin answer and source-cell receipt.
4. Inspect a model-generated answer and its input/output token receipts.
5. Show the cache experiment, including stale-source controls.
6. End with the limitations slide.

Speaker note: The dashboard reads saved artifacts. Opening or refreshing it does not initiate a new billable evaluation. Label the demonstration as inspection of recorded results. Avoid a live rerun during presentation unless quota availability has been checked.

## Backup slide 23 — Likely viva questions

**What is the main contribution?** An explicit financial verification contract covering source operands, answer checks and eligibility for memory storage/reuse, integrated with an existing RAG workflow.

**Why does coverage equal 100% while precision is 94.1%?** The system attempts all 17 labelled answerable questions, while the automated scorer credits 16. Coverage measures willingness to answer; precision measures correctness among attempted answers.

**Why only 20 questions?** This is a development benchmark. It supports debugging and bounded demonstrations, not broad generalization or statistical superiority claims.

**Is Recall@K conventional retrieval recall?** The dashboard retains that label for an any-accepted-source success rate. It does not measure the fraction of every relevant fact or document retrieved. State the formula when presenting.

**Did you use provider prompt caching?** We measured checked answer-cache reuse. The provider prompt-cache probe did not confirm cached tokens or discounts.

**Is every latest answer generated by an LLM?** No. Seven use verified statement tools, twelve use model generation, and one is a company-scope refusal. The benchmark evaluates the complete hybrid system.

**Is the system faster than every historical version?** No. Recorded latest elapsed mean is 44.49 s and includes quota waits. Processing excluding recorded waits is 2.00 s. Differing timing and provider conditions prevent a controlled across-version latency claim.

**Did you beat HiREC, FinSage or Zep?** No reproduced full-system superiority is established. The literature motivates our design, and one published numerical example provides a narrowly verified case study.

**Why not claim 100% accuracy after identifying reference issues?** Reference corrections require independent review and consistent rescoring across configurations. Until then, retain the provisional measured result.

## Evidence and writing checklist

- Preserve the visible qualifiers on slides 14–18 when copying them into PowerPoint.
- Use the current 16-correct result, not the older 10-correct Latest run.
- Use 44.49 s for instrumented elapsed latency. Keep 2.00 s explicitly labelled as excluding recorded quota waits.
- Do not call source-match success rate factual context recall.
- Treat the historical CE row as historical only.
- Do not describe the supplied documents as independently authenticated filings.
- The main run disables answer-cache/memory reuse. Cache and memory experiments are separate evidence.
- Present contributions as proposed and implemented. Global novelty and published-baseline superiority remain unestablished.
