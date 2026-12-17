# Source-Bound Verification for Financial RAG Answers and Memory Admission: A Component Study

## Abstract

Retrieval-augmented generation can retrieve a relevant financial report while still producing a value associated with the wrong fiscal period, currency or scale. Persisting such a response can promote an answer error into reusable financial knowledge. This paper specifies and evaluates a financial fact-admission policy that binds an explicit claim to its requested metric and period, normalized monetary quantity, evidence identifiers and current source contents. The policy is implemented within a financial RAG system with dense–lexical retrieval, optional graph evidence and answer validation. A source-grounded component study uses 37 programmatically extracted fact receipts from 12 documents within a 13-document corpus. It constructs 69 supported candidates, including equivalent-scale expressions, and 143 corrupted candidates. The validator and admission gate each reject all 143 corrupted candidates while accepting all 69 supported candidates. In a separate 111-case source-refresh study, authoritative rehydration rejects 74 attempts backed by revised or deleted sources and accepts 37 unchanged-source controls. These results establish bounded protective behavior at the validation and admission boundaries. A subsequent constructed read-time audit rejects 74 stale stored-record fixtures while retaining 37 unchanged records. These experiments do not establish transactional update safety, end-to-end QA improvements, or superiority over published systems. A separate exact source-cell adapter also corrects a published numerical failure case under verified input access. The contribution is a concrete verification contract and reproducible component evidence, rather than a new retrieval algorithm.

Keywords: financial question answering; retrieval-augmented generation; persistent memory; evidence provenance; financial validation; component ablation.

## 1. Introduction

Financial reports repeat similar metric names across reporting periods and may place annual, quarterly, GAAP and non-GAAP figures near one another. A retrieved passage can therefore be topically relevant without establishing the particular fact requested. A numerical answer must preserve the relationship among entity, metric, reporting period, value, unit and evidence. Correct retrieval alone does not certify that relationship.

Memory introduces an additional enforcement point. A generated answer may be useful for the current interaction, but its promotion into persistent knowledge requires an explicit admission decision. An upstream success flag is insufficient if it does not establish that the candidate fact matches the current authoritative source. Equally, a previously supplied passage may be inappropriate for admission after its source has been revised or removed.

This paper investigates a narrow operational gap: how to decide whether an explicit financial fact is eligible to enter persistent RAG memory. The proposed policy requires current-source rehydration and financial fact binding before admission. It is conservative: ambiguous or unsupported claims are not promoted to memory even when generation completed successfully. It complements retrieval and answer correction rather than replacing them.

The study makes three contributions: (1) an implemented admission contract that combines financial fact binding with current-source verification; (2) a reproducible, source-grounded corruption audit that reports both invalid acceptance and valid rejection; and (3) an isolated source-refresh ablation covering unchanged, revised and deleted evidence. The validator and memory gate are two enforcement points sharing financial utilities, not two independent algorithmic novelties. The experiments establish the behavior of these mechanisms within their stated scope; they do not establish priority over all prior financial-memory methods.

## 2. Related Work and Research Gap

HiREC addresses confusion among standardized financial documents through hierarchical retrieval and evidence curation, including complementary queries for missing evidence [1]. FinSage combines financial-document preprocessing, multiple retrieval paths and specialized reranking [2]. Both motivate strong evidence acquisition, but a retrieved or generated answer still needs a separate policy before it becomes a persistent financial record. Our investigation concerns this admission boundary. We do not claim to surpass either system's reported QA results.

CRAG evaluates retrieval quality and triggers corrective retrieval actions, including web search [3]. Self-RAG trains reflection tokens that control retrieval, generation and critique [4]. These methods show that correction and self-assessment are established research directions. Our distinction is the explicit, programmatic binding of financial claims to current source contents at memory admission; implementing bounded correction alone would not be a new contribution.

Zep provides temporal agent memory through Graphiti, including temporal extraction and edge invalidation [5]. Consequently, temporal memory and invalidation cannot be claimed as new concepts here. Our study instead isolates a financial admission contract with value, currency, scale, fiscal-period and evidence checks. We have not reproduced Zep or measured superiority over its memory policies. RAGAS supplies automated metrics for retrieval and generation quality [6]; using those metrics is an evaluation choice, not methodological novelty.

Table 1 summarizes the relationship to prior work. The distinctions are inferred from the reported method and evaluation scopes, not assertions that the authors explicitly identified or failed to solve our exact problem.

| Prior work | Established mechanism | Boundary examined in this study |
|---|---|---|
| HiREC [1] | Hierarchical retrieval and complementary evidence curation | Admission eligibility after evidence acquisition |
| FinSage [2] | Multi-aspect financial-document retrieval and reranking | Explicit financial fact binding before persistence |
| CRAG [3] | Retrieval-quality evaluation and corrective retrieval | Authoritative internal-source verification at admission |
| Self-RAG [4] | Trained retrieval/generation reflection | Programmatic checks around an existing generator |
| Zep [5] | Temporal graph memory and invalidation | A narrow financial admission contract, not replacement of temporal memory |

The gap addressed is therefore a separation of responsibilities: answer generation, evidence relevance and persistent financial-fact admission are distinct decisions. Our evidence concerns the last decision and its supporting validation checks.

## 3. Methodology

### 3.1 System context

The surrounding application uses dense and BM25 retrieval, optional Neo4j-linked evidence, context selection, generation, financial validation and bounded answer correction. LangGraph organizes the workflow. Short-term conversation state and persistent company memory exist as separate services. These technologies enable implementation but are not themselves claimed as research novelty.

The admission policy is generator-independent: it consumes the question, generated answer, validation status, supplied source chunks and authoritative source lookup. The component study does not call an LLM. A separate application-level QA study uses its configured API generator; its incomplete results are not used as evidence for the completed experiments reported here.

### 3.2 Financial fact representation

A candidate fact is represented by a requested metric and fiscal period together with a normalized quantity. The quantity includes a numerical value, monetary currency and unit type. Unit types distinguish amounts, per-share values, percentages and percentage-point changes. For example, an amount expressed in billions can match an equivalent expression in millions after normalization; a percentage is not interchangeable with percentage points.

Workspace and company scope constrain evidence lookup. Source receipts retain document, chunk and evidence identifiers and a hash over source identity and exact contents. The hash is an admission receipt, not a mechanism that automatically invalidates every downstream record.

### 3.3 Admission contract

Let q denote the question, a the candidate answer, S the supplied chunks and D the current scoped source store. Admission requires the conjunction of five conditions:

A(q, a, S, D) = V AND B AND P AND C AND E.

V requires a successful validation result and excludes execution errors and refusals. B requires one unambiguous financial metric–period claim matching the question. P requires supplied evidence identifiers to rehydrate to an appropriate current document and chunk. C requires the current and supplied source identities and contents to agree. E requires a matching source fact and excludes additional unverified quantities. These conditions summarize the implemented contract; they are not a formal proof of semantic correctness.

The admission sequence is:

1. Reject unsuccessful, abstaining or uncertain results.
2. Parse the requested metric and fiscal period; reject unsupported ambiguity.
3. Extract an explicit candidate fact and normalize its quantity.
4. Resolve its evidence identifiers against the current scoped source store.
5. Verify document identity, chunk contents and evidence membership.
6. Match metric, period, normalized quantity, unit and currency to source support.
7. Admit with a provenance receipt only if every required check passes.

Derived calculations, unsupported growth/change queries, ambiguous multi-period answers and unresolved table columns are not treated as reported single facts by this conservative admission policy. Rejecting an admission candidate does not necessarily mean that the underlying question is unanswerable; it means the candidate does not meet the persistence contract.

### 3.4 Answer-validation boundary

The answer validator also checks numerical quantities and financial associations against supplied evidence. This is separate from memory admission, which rehydrates current evidence and applies its own gate. Keeping both boundaries prevents a caller-provided PASS status from being the sole basis for storing a fact. However, the two functions share parsing utilities, so their measurements are correlated.

### 3.5 Source updates

At admission, supplied old evidence is compared with current authoritative contents. If the source is revised or no longer rehydrates, admission is rejected. This is a fail-closed policy: even a harmless textual edit can require renewed verification. The original admission experiment does not test read-time reuse. The revised production memory path additionally rehydrates source evidence on reads, checks stored source hashes and scope, and revalidates the stored financial fact. Unverified legacy records are excluded without deletion. This is read-time filtering, not automatic propagation throughout a memory graph.

### 3.6 Experimental exact operand binding

An experimental adapter binds free-cash-flow operands to uniquely identified year columns and row labels in an explicitly scaled HTML source table. It computes with Decimal arithmetic, preserving source precision and handling capital expenditure as an outflow magnitude. It rejects proposed operands that differ from the source cells and fails closed on missing or ambiguous bindings. The reported FCF row is an independent consistency check, not an input to the calculation. The revised shared calculation workflow invokes this adapter for supported HTML evidence with explicit annual period and USD metadata. The frozen QA benchmark is unchanged; arbitrary PDF tables are not covered by this narrow adapter.

## 4. Experimental Design

### 4.1 Corpus and source receipts

The experiment uses a frozen corpus of 13 supplied financial documents, containing 782 stored chunks. The source-bound receipt set contains 37 explicit financial facts from 12 of those documents; the receipt audit therefore does not cover every document or evidence type in the corpus. Each receipt records the original source quote and evidence identity. Before case construction, the quote must occur verbatim in its rehydrated frozen chunk.

The receipts were produced programmatically for supported quarterly-prose patterns. They are not independent human gold annotations. This selection favors cases that the existing extraction policy can represent and limits conclusions about unrestricted financial language, images and tables.

### 4.2 Constructed financial cases

For each receipt, a supported answer states its metric, fiscal period and amount. Controlled mutations alter the candidate's period, currency or value. For amount facts, a further mutation substitutes millions for billions while retaining the displayed numeral. Equivalent-scale positive controls express the same value in millions. Per-share quantities do not receive an amount-scale mutation.

| Case family | Number | Expected decision |
|---|---:|---|
| Supported source-bound fact | 37 | Accept |
| Equivalent monetary scale | 32 | Accept |
| Wrong fiscal period | 37 | Reject |
| Wrong currency | 37 | Reject |
| Wrong numerical value | 37 | Reject |
| Wrong monetary scale | 32 | Reject |
| Total | 212 | 69 accept; 143 reject |

All candidates are constructed, not natural model errors. Several candidates share one underlying fact. Accordingly, the 212 cases are not treated as 212 independently sampled questions.

### 4.3 Source-refresh cases

Each receipt produces three scenarios: an unchanged authoritative source, a controlled monetary revision with the old supplied answer retained, and deletion of the original supporting chunk. The 111 scenarios therefore contain 37 valid controls and 74 expected rejections. Revisions and deletions occur only in a read-only snapshot adapter; the production corpus and stored memories are not edited.

### 4.4 Ablations and measurements

The financial gate is compared with an explicit gate-disabled control that accepts the supplied successful candidate without financial verification. The validator-disabled control similarly omits answer validation. These controls illustrate what the checks prevent; they are deliberately weakened mechanism ablations, not V0, HiREC, FinSage or realistic estimates of a published system's performance.

For source refresh, the ablation retains financial admission checks but treats the supplied old source as authoritative, removing the fresh-source lookup. This isolates source rehydration from the other admission checks.

Measurements are invalid acceptance count and valid retention count. An invalid acceptance rate divides accepted corrupted cases by all corrupted cases; valid rejection rate divides rejected valid cases by all valid cases. No p-value or confidence interval is presented because the constructed, clustered cases do not justify population-level inference. Exact case counts are the primary results.

## 5. Results

### 5.1 Financial binding and memory admission

| Enforcement point | Invalid accepted with mechanism disabled | Invalid accepted with mechanism enabled | Valid retained with mechanism enabled |
|---|---:|---:|---:|
| Answer validation | 143/143 | 0/143 | 69/69 |
| Persistent fact admission | 143/143 | 0/143 | 69/69 |

Both enforcement points reject every corrupted candidate in this audit while accepting the original and equivalent-scale controls. The observed improvement concerns acceptance decisions in the constructed cases. The disabled controls accept all candidates by design; the comparison must not be interpreted as a measured reduction in a real baseline system's naturally occurring error rate. The identical results at both boundaries are consistent with their shared financial utilities and do not constitute independent replication.

### 5.2 Current-source verification

| Source scenario | Cases | Admitted without authoritative refresh | Admitted with authoritative refresh |
|---|---:|---:|---:|
| Unchanged source | 37 | 37 | 37 |
| Financially revised source; old supplied answer | 37 | 37 | 0 |
| Deleted supporting chunk | 37 | 37 | 0 |

Source refresh rejects all 74 obsolete-source admission attempts and retains all unchanged controls. This is evidence that the implemented admission path does not rely exclusively on a stale supplied chunk in these scenarios. The separate revision audit described in Section 7 tests blocking stored-record fixtures at read time; this admission experiment alone does not establish that behavior.

### 5.3 Interpretation

The results support a limited resolution of the identified trust-boundary problem: within the supported explicit-fact domain, persistent admission no longer depends only on a validation flag and supplied provenance. It verifies the candidate against current source contents. This is a concrete engineering improvement with reproducible evidence. The study does not show that financial hallucination, incomplete comparisons or stale memory have been solved generally.

The application also has a separate historical 20-question QA comparison and RAGAS evaluator. Those results are excluded from the completed result tables because execution and scoring audits remain unresolved. In particular, a short reference answer can cause an automatic factual-agreement judge to penalize correct company or period details. High faithfulness also does not establish that an answer actually satisfies an answerable question. These observations motivate separate reporting of source support, task correctness and refusal behavior.

### 5.4 Verification of a published numerical failure case

HiREC Appendix F, Table 23 reports a numerical generation failure despite relevant retrieved evidence [1]. We re-executed its reported rounded-operand program and checked an exact source-cell adapter against the issuer's original release [7].

| Case | Proposed calculation | Source-bound calculation | Result |
|---|---|---|---|
| Published FY2020 example | 3700 - 461 = 3239 | 3676.2 - 460.8 = 3215.4 | Rounded operands rejected; exact result matches issuer |
| Adjacent FY2019 constructed control | 2807 - 538 = 2269 | 2807.0 - 537.6 = 2269.4 | Rounded operands rejected; exact result matches issuer |

The FY2020 absolute error is 23.6 million USD. This corrects the specific reported numerical case with independently obtained issuer inputs; it is not a new HiREC model run, full-system reproduction or aggregate benchmark gain. The adjacent-year case is a constructed control, not another published failure. Eight regression checks cover period selection, ambiguity, sign, unit/currency, missing operands and independence from the reported-answer cell. Exact arithmetic and table lookup are established techniques; this small case study does not establish algorithmic novelty.

## 6. Discussion

### 6.1 What gap is addressed?

The mechanism addresses the risk of promoting an insufficiently verified generated financial claim into persistent memory. The technique is current-source rehydration combined with explicit metric–period–quantity binding. The supporting evidence is the rejection/retention behavior in Sections 5.1 and 5.2. This claim is narrower and more reproducible than claiming that graph retrieval, workflow orchestration or a semantic cache makes a financial RAG system reliable.

This contribution complements HiREC's evidence acquisition [1], FinSage's financial retrieval [2], corrective/self-reflective RAG [3,4], and temporal agent memory [5]. We do not assert that those papers contain defective memory policies or that this study outperforms their implementations. A direct superiority claim would require implementing the closest admission or memory baseline under matched conditions.

### 6.2 Reliability versus coverage

A conservative contract can prevent incorrect admission while declining to store valid complex facts. The zero observed valid-rejection count applies only to the selected supported controls, not to unrestricted QA. Ambiguous tables, calculations and multi-period statements are outside the current admission domain. A broader evaluation must measure how frequently these restrictions prevent useful memory creation, alongside erroneous acceptance.

### 6.3 Confidentiality and efficiency

The completed component experiments execute locally, without inference calls or production-memory writes. This does not establish end-to-end confidentiality of the deployed application, which can send selected evidence to an API generator. Nor does the absence of inference in these checks establish a measured token or cost advantage for the full QA pipeline. Generation, automatic evaluation and infrastructure costs must be reported separately in any future efficiency comparison.

## 7. Limitations and Future Work

The evidence is limited to a small, single-company development corpus and a programmatically selected explicit-fact subset. Mutation labels follow their construction rather than independent source adjudication. The cases align with known policy checks, so perfect results are not evidence of broad financial understanding. Tables, charts, restatements with complex semantics and naturally occurring model errors require independent evaluation.

The source-refresh experiment simulates updates in a snapshot adapter. It does not exercise transactional document replacement, concurrent updates, persistent-memory writes or dependency-wide invalidation. A subsequent production-policy comparison uses 37 source-bound stored-record fixtures across unchanged, revised and deleted source snapshots: the preserved previous reader returns 74/74 stale records, whereas the revised reader returns 0/74; both retain 37/37 unchanged records. These are constructed read-time tests without production database writes, rather than a persistent cross-conversation lifecycle experiment. In 12 constructed rounded-operand revenue-growth cases, the revised calculator recovers six exact results and refuses six ambiguous cases; the previous calculator recovers none exactly.

The experimental arithmetic adapter only supports explicitly labeled USD-million HTML tables, requires verified source access, and is integrated only into the revised shared calculation route for that supported format, not the frozen QA workflow. Its single published-case result cannot establish generalization. The present evidence also lacks a reproduced published admission baseline, held-out multi-company data and an end-to-end ablation isolating the proposed gate. Thus novelty and generalization are not established by the component scores alone. The nearest-term extensions are a human-adjudicated financial memory benchmark, broader negative controls and matched warm/cold conversational runs.

## 8. Conclusion

This study specifies and evaluates an admission boundary for explicit financial facts in a RAG system. Financial binding rejects 143 constructed corrupted candidates while preserving 69 supported candidates at both validation and admission. Authoritative source rehydration additionally rejects 74 admission attempts supported by revised or deleted evidence while preserving 37 unchanged controls. An additional source-cell verification experiment corrects one published numerical failure case under verified input access. These results demonstrate bounded protections against unsafe fact admission and operand transcription errors. They support using explicit financial and current-source checks before persistence, while leaving end-to-end QA benefits, transactional long-term memory safety and superiority over existing memory systems for subsequent evaluation.

## Reproducibility and Data Provenance

The executable audit is `scratch/run_three_claim_audit.py`. Its final raw artifact is `eval_artifacts/raw/three_claim_audit/20261019T080514401106Z/report.json`. It contains individual candidates, expected/observed decisions, source identities and quotes, controlled revisions, code hashes and input hashes. The corpus snapshot hash is `1c19ddac99a3206a16267c346b024bc18a1ca4328e9120312540bb6172b40e94`; the receipt-set hash is `81cfee93175ed34503fafd9c5cac5da6f41a011d4ddf966db9e13c5af92ae5c3`. Raw QA traces and prior evaluation results are preserved separately. The input documents are treated as supplied corpus evidence; this study does not independently authenticate their publication provenance.

No independent external-expert certification is claimed. Any project review or AI-assisted writing should be disclosed according to the target venue's policy. Author names and institutional metadata must be supplied by the submitting authors.

## References

[1] J. Choe, J. Kim, and W. Jung. Hierarchical Retrieval with Evidence Curation for Open-Domain Financial Question Answering on Standardized Documents. Findings of ACL, 2025. https://aclanthology.org/2025.findings-acl.855/

[2] X. Wang et al. FinSage: A Multi-aspect RAG System for Financial Filings Question Answering. arXiv:2504.14493, 2025. https://arxiv.org/abs/2504.14493

[3] S.-Q. Yan, J.-C. Gu, Y. Zhu, and Z.-H. Ling. Corrective Retrieval Augmented Generation. arXiv:2401.15884, 2024. https://arxiv.org/abs/2401.15884

[4] A. Asai, Z. Wu, Y. Wang, A. Sil, and H. Hajishirzi. Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection. arXiv:2310.11511, 2023. https://arxiv.org/abs/2310.11511

[5] P. Rasmussen, P. Paliychuk, T. Beauvais, J. Ryan, and D. Chalef. Zep: A Temporal Knowledge Graph Architecture for Agent Memory. arXiv:2501.13956, 2025. https://arxiv.org/abs/2501.13956

[6] S. Es, J. James, L. Espinosa Anke, and S. Schockaert. RAGAs: Automated Evaluation of Retrieval Augmented Generation. EACL System Demonstrations, pp. 150–158, 2024. https://aclanthology.org/2024.eacl-demo.16/


[7] General Mills, Inc. General Mills Reports Results for Fiscal 2020 and Outlines Fiscal 2021 Priorities. July 1, 2020. https://investors.generalmills.com/press-releases/press-release-details/2020/General-Mills-Reports-Results-for-Fiscal-2020-and-Outlines-Fiscal-2021-Priorities/default.aspx

Published-case artifact: `eval_artifacts/raw/published_failure_verification/20261019T084501769766Z/report.json`. Reproduce with `scratch/run_published_failure_case.py`. The original 13-document corpus and frozen QA implementation remain unchanged.
