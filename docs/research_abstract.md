# Finance Intelligent Analyst — Research Abstract

## Abstract

Financial documents such as annual reports, regulatory filings, earnings reports, and audit reports combine narrative text, structured tables, figures, and financial facts, requiring analytical systems to provide answers that are accurate, numerically reliable, and traceable to their original sources. Conventional retrieval-augmented generation (RAG) systems often rely primarily on semantic retrieval and allow language models to perform numerical reasoning, while source verification and citation validation are typically applied only after answer generation. These limitations can lead to unsupported claims, numerical errors, and loss of source-level traceability.

We present **Finance Intelligent Analyst**, an evidence-grounded multimodal hybrid RAG framework for financial document analysis. The framework converts heterogeneous document content into structured, provenance-preserving evidence objects that retain document, page, section, and source-location information. Retrieval is performed through a query-aware routing mechanism that conditionally selects dense vector retrieval, lexical BM25 retrieval, and graph-based retrieval according to query requirements. When multiple retrieval strategies are selected, their results are fused using Reciprocal Rank Fusion and subsequently reranked using a cross-encoder. Retrieved evidence can then undergo context expansion to reconstruct relevant surrounding financial information. Numerical questions are delegated to a deterministic calculation module rather than relying on language-model arithmetic, while a validation layer checks evidence support, numerical consistency, and citation correctness before returning an answer. Bounded self-correction enables one targeted retrieval-and-regeneration attempt for unsupported or inconsistent responses, followed by abstention when sufficient evidence cannot be established. A version-aware semantic cache and conversation-aware query rewriting are used selectively to reduce latency and support contextual follow-up questions.

The framework is evaluated against a conventional RAG baseline and progressively augmented ablation variants to quantify the contribution of hybrid retrieval, graph-based retrieval, reranking, evidence context expansion, deterministic calculation, validation, and self-correction. Evaluation considers retrieval effectiveness, answer correctness, numerical accuracy, citation correctness, abstention performance, and end-to-end latency. The study aims to determine whether structure-aware evidence grounding and query-adaptive hybrid retrieval can improve the reliability and traceability of financial question answering while maintaining practical inference latency.

**Keywords:** retrieval-augmented generation, financial question answering, multimodal document analysis, hybrid retrieval, evidence grounding, numerical verification, citation validation, self-correction

---

## Architectural Principles (Ablation-Driven)

1. **Structured Evidence Objects**: Complete transition from "text spans" to fully structured objects preserving document, page, section, and bbox provenance.
2. **Conditional Query-Aware Routing**: Dense + BM25 + Neo4j are executed conditionally based on query requirements, rather than unconditionally on every query.
3. **Evidence Context Expansion**: Parent/child/superchunk expansion is performed *after* reranking, specifically targeted at selected evidence, rather than unconditionally during indexing/retrieval.
4. **Deterministic Calculator**: Core module for handling numerical reasoning securely off-LLM.
5. **Precise Validation**: Validates evidence support, numerical consistency, and citation correctness explicitly.
6. **Bounded Self-Correction**: One targeted retry, strictly enforced, followed by abstention.
7. **Multimodal Justification**: True multimodal execution requires testing on table/figure/image-derived evidence to substantiate the claim.
