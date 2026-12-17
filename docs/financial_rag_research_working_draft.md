# Source-Grounded Financial Question Answering with Verified Memory Admission

**Working research draft — 19 October 2026.** Component measurements below are complete. End-to-end generation and RAGAS evaluation remain in progress. This draft is not a claim of accepted novelty or superiority over published systems.

## Abstract

Financial question answering requires more than retrieving semantically relevant passages: a reported value must remain bound to its metric, fiscal period, currency, scale and source. We study a source-grounded RAG architecture combining hybrid retrieval, graph-linked evidence, explicit financial validation and guarded admission of generated facts into persistent memory. A fact is eligible for admission only when it matches a current authoritative source and passes the financial checks. We evaluate these enforcement boundaries separately from end-to-end answer quality. In constructed audits derived from 37 programmatically source-bound financial facts, both the validator and admission gate reject 143 corrupted candidates while retaining 69 valid candidates. Authoritative source refresh rejects 74 admission attempts backed by revised or deleted sources while retaining 37 unchanged-source cases. These are mechanism ablations, not independently sampled QA results. A matched 20-question, three-configuration development study and separate RAGAS judging measure answer/context quality; final comparative scores are pending. The results establish bounded protective behavior, while the benefit and safety of persistent memory reuse require further conversational and document-update evaluation.

## 1. Problem and research question

Financial documents repeat similar labels across quarters, include annual and quarterly figures on the same page, and express values using different units. A plausible generated answer can therefore contain the right number attached to the wrong period or metric. Persisting that answer introduces an additional risk: an unsupported fact can be treated as evidence in a later conversation.

Our research question is: **Does enforcing current-source identity and explicit financial fact binding at validation and memory admission reduce erroneous acceptance without rejecting supported facts?** A separate, unfinished question concerns downstream answer accuracy and efficiency.

## 2. Related work and the proposed distinction

The following are design distinctions and experiment motivations, not demonstrated weaknesses that our system has surpassed.

| Work | Relevant mechanism | Distinction investigated here |
|---|---|---|
| [HiREC, 2025](https://arxiv.org/abs/2505.20368) | Hierarchical retrieval and evidence curation for financial QA | Explicit financial admission checks against current source contents; complementary retrieval alone is not a new contribution |
| [FinSage, 2025](https://arxiv.org/abs/2504.14493) | Multi-aspect financial-document retrieval | Separate measurement of source-bound acceptance errors, rather than inferring safe memory behavior from retrieval performance |
| [CRAG, 2024](https://arxiv.org/abs/2401.15884) | Retrieval evaluation and corrective actions, including web evidence | A local authoritative-source check at the financial-memory boundary; internal evidence retrieval does not itself establish confidential processing |
| [Self-RAG](https://arxiv.org/abs/2310.11511) | Trained reflection tokens for retrieval, generation and critique | Explicit programmatic financial checks around an existing generator; no claim of improved accuracy or lower cost versus Self-RAG without matched experiments |
| [RAGAs, EACL 2024](https://aclanthology.org/2024.eacl-demo.16/) | Automated RAG evaluation | Evaluation instrument used alongside financial checks and project-review judgments; using RAGAS is not methodological novelty |

The **contribution candidate** is the application and empirical characterization of a source-grounded financial admission policy integrated with QA validation. Its originality relative to the closest financial-memory methods still needs a focused literature assessment. LangGraph, Neo4j, RAGAS and combining retrieval methods are implementation choices rather than novelty claims.

## 3. Method

The system analyzes the question, retrieves dense/lexical candidates, optionally adds graph-linked source evidence, selects context, generates an answer, validates it, and applies bounded correction. Persistent memory is a separate boundary. A single financial fact is considered for admission only when its metric and requested fiscal period are unambiguous, its normalized amount/unit/currency match the source, provenance identifiers rehydrate to the current scoped source, supplied source contents match current contents, and unsupported additional quantities are absent.

The conservative policy does not promote unresolved table columns or ambiguous multi-period comparisons into trusted single facts. This protects covered cases at the cost of limited admission coverage. Source refresh occurs at admission; the present method has not established automatic invalidation of all previously stored records after document replacement.

## 4. Evaluation design

**Component ablations.** A frozen 13-document corpus supplies 37 source-bound receipts. Supported candidates and deliberate mutations generate 212 financial cases: 69 valid and 143 invalid. Removing the fact gate or validator is an explicit weakened mechanism ablation, not a V0 or published baseline. A second audit creates 37 unchanged, 37 financially revised and 37 deleted-source scenarios. Removing authoritative refresh preserves the financial gate while trusting the old supplied chunk.

**End-to-end comparison.** The main study compares V1 hybrid, V1 hybrid plus graph, and an API adaptation of HiREC, with the same corpus, questions, generator and context budget. The adaptation differs from the authors' implementation and is labeled accordingly. Conversation history is reset and memory/cache reuse disabled. This isolates retrieval configurations and cannot establish memory benefits. The historical 20 questions are a development retest, not a held-out generalization benchmark.

**Automatic evaluation.** RAGAS 0.3.3 evaluates actual saved answers and source contents with a distinct GPT-OSS 120B API judge, using faithfulness, factual correctness and context recall. Factual correctness/context recall exclude unanswerable and clarification cases. Undefined scores and failures remain null, denominators are shown, and partial comparisons use matched question subsets. Automatic judges can disagree with project reviewers. A faithful refusal can still be an incorrect answer to an answerable question; faithfulness must not substitute for supported-answer accuracy.

## 5. Completed component results

| Enforcement boundary | Invalid accepted without mechanism | Invalid accepted with mechanism | Valid retained |
|---|---:|---:|---:|
| Financial validation | 143/143 | 0/143 | 69/69 |
| Financial memory admission | 143/143 | 0/143 | 69/69 |
| Current-source refresh at admission | 74/74 | 0/74 | 37/37 |

Validation and admission share the same constructed cases and parsing utilities. Their results are two enforcement points, not independent replications. The source-refresh audit demonstrates rejection of obsolete-source admission attempts, not correction of already-stored memories.

The end-to-end/RAGAS comparison table must be filled from the completed saved evaluation, not from these component percentages. Final answer quality, confidence intervals, token/cost advantages and paper superiority are **not yet established**. Generation usage and evaluator usage must be reported separately.

## 6. Limitations and next experiments

The corpus is small and single-company; constructed errors are not representative of all naturally occurring failures. Programmatic source receipts do not independently certify PDF/table extraction. The parser covers explicit financial facts and deliberately rejects some valid complex cases. The source-change study uses controlled in-memory revisions and performs no actual persistent-memory lifecycle test. The current QA run has no warm-memory ablation. Human-review recommendations supplied in chat have mixed AI-assisted provenance and cannot be relabeled as external expert review. Some textual refusals conflict with stored abstention flags and need separate audited reconciliation.

To establish the memory contribution, evaluate matched warm/cold conversations and document updates, including stale-memory reuse and invalidation propagation. To establish generalization, freeze an additional held-out/public financial QA set. To establish superiority over an existing paper, reproduce or explicitly adapt its method and report matched conditions rather than comparing unrelated published scores.

## 7. Current conclusion

Explicit financial checks and current-source rehydration prevent the constructed erroneous acceptances tested here while retaining the corresponding supported cases. The system therefore has measurable bounded protections at validation and memory admission. Whether they produce better end-to-end financial QA or safe, efficient long-term memory remains an experimental question.

## Reproducibility

- Component protocol and final raw artifact: `docs/three_measured_financial_protections.md`.
- RAGAS setup and commands: `docs/ragas_evaluation_protocol.md`.
- Component raw report: `eval_artifacts/raw/three_claim_audit/20261019T080514401106Z/report.json`.
- Main study and RAGAS outputs: `eval_artifacts/research_studies/20261018T225157518299Z/`.
