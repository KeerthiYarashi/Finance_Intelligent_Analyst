# Evaluation Protocol: Finance Intelligent Analyst

This document establishes the experimental evaluation protocol for comparing the baseline system (V0) and the improved evidence-grounded framework (V1). All definitions and scoring mechanisms match the methodology originally applied in `notebooks/00_v0_baseline_rag.ipynb` and `results/v0/`.

---

## 1. Document Corpus
The evaluation corpus consists of Microsoft Corporation financial reports:
- **Company**: Microsoft Corporation (`microsoft`)
- **Filing Type**: Quarterly Earnings Press Releases containing narrative text, GAAP/non-GAAP reconciliations, financial statement tables, and segment breakdowns.
- **Reporting Period**: Fiscal Year 2026 (FY26: Q1, Q2, Q3, Q4)
  1. `PressReleaseFY26Q1.pdf` (Three months ended September 30, 2025; 11 pages, 19,477 characters)
  2. `PressReleaseFY26Q2.pdf` (Three months ended December 31, 2025; 11 pages, 21,597 characters)
  3. `PressReleaseFY26Q3.pdf` (Three months ended March 31, 2026; 11 pages, 21,392 characters)
  4. `PressReleaseFY26Q4.pdf` (Three and twelve months ended June 30, 2026; 12 pages, 25,122 characters)
- **Total Corpus Size**: 4 documents, 45 pages, SHA256 manifest fingerprinted in V0.

---

## 2. Evaluation Query Dataset
The query set contains 20 curated questions (`results/v0/evaluation_dataset.json`), partitioned into 17 answerable and 3 unanswerable questions:

- **Answerable Queries ($n=17$)**:
  - `Q01`: What was Microsoft's total revenue in Q4 FY26? (`direct_factual`)
  - `Q02`: What was net income in Q2 FY26? (`direct_factual`)
  - `Q03`: How much did Microsoft return to shareholders in Q2 FY26? (`direct_factual`)
  - `Q04`: What was Microsoft's full-year FY26 revenue? (`numerical_extraction`)
  - `Q05`: What was the annual revenue run rate of Microsoft's AI business? (`numerical_extraction`)
  - `Q06`: What was the operating margin in each quarter of FY26, and is the trend rising or falling? (`numerical_reasoning`)
  - `Q07`: What was the YoY revenue growth rate for Q4 FY26? (`numerical_reasoning`)
  - `Q08`: Compare net income across all four quarters of FY26. Which quarter had the highest? (`cross_quarter_comparison`)
  - `Q09`: What was total revenue in the latest quarter? (`temporal`)
  - `Q10`: How did revenue in Q4 FY26 compare with Q4 FY25? (`temporal`)
  - `Q11`: Which business segment grew fastest in Q3 FY26, and by how much? (`segment_analysis`)
  - `Q12`: What was the revenue change for Windows OEM and Devices in Q4 FY26? (`segment_analysis`)
  - `Q13`: What did management say about AI strategy or investment? (`management_commentary`)
  - `Q14`: What risks or challenges are mentioned in the financial documents? (`risk`)
  - `Q15`: Summarize the key financial highlights of Q4 FY26 in three sentences. (`summary`)
  - `Q19`: What was the growth in the latest period? (`ambiguous`)
  - `Q20`: What was net income in the most recent quarter? (`temporal`)

- **Unanswerable / Trap Queries ($n=3$)**:
  - `Q16`: Was a per-share dividend amount and record date declared? (`abstention` — corpus provides total dividends but omits per-share record dates)
  - `Q17`: What is the CEO's personal shareholding in 2015? (`trap` — 2015 data does not exist in FY26 corpus)
  - `Q18`: What was Apple's revenue in Q4 2026? (`trap` — out-of-corpus company)

---

## 3. Metric Definitions & Rubrics

### 3.1 Retrieval Metrics (Recall@k and MRR)
- **Scope**: Computed strictly over the 17 answerable queries with non-empty gold sources (`relevant_sources`).
- **Hit Condition**: For rank $r \in [1..k]$, a retrieved document/chunk is considered a hit if its source document filename matches `gold["relevant_sources"]`.
- **Recall@k**: Fraction of evaluated queries where at least one gold source appears within the top-$k$ retrieved candidates:
  $$\text{Recall@}k = \frac{1}{|Q_{\text{ans}}|} \sum_{q \in Q_{\text{ans}}} \mathbb{I}(\min_{r \in \text{Ranks}(q)} r \le k)$$
- **Mean Reciprocal Rank (MRR)**:
  $$\text{MRR} = \frac{1}{|Q_{\text{ans}}|} \sum_{q \in Q_{\text{ans}}} \frac{1}{\min_{r \in \text{Ranks}(q)} r}$$
  where queries with no gold source retrieved receive a reciprocal rank of 0.

### 3.2 Answer Quality and Abstention
- **Abstention Detection**: An answer is classified as an abstention if it matches standard abstention markers ("not available", "not provided", "cannot be determined", "not specified", "not mentioned", "no information", "does not contain", "not found in").
- **Classification Categories**:
  - **Correct Abstention**: Query is unanswerable ($n=3$) and the system abstained.
  - **False Abstention** (`Abstention-Incorrect`): Query is answerable ($n=17$) but the system refused to answer.
  - **Correct Answer**: Query is answerable, system did not abstain, and all gold `acceptable_keywords` appear in the response.
  - **Partially Correct Answer**: Query is answerable, system did not abstain, and at least one (but not all) gold `acceptable_keywords` appear in the response.
  - **Incorrect Answer**: Query is answerable, system did not abstain, and zero gold keywords appear.
  - **Hallucination**: Query is unanswerable, but the system attempted to generate a factual response instead of abstaining.

### 3.3 Numerical & Temporal Metrics
- **Numerical Accuracy ($n=6$)**: Evaluated over the 6 queries categorized under `direct_factual`, `numerical_extraction`, or `numerical_reasoning` containing specific numerical targets (Q01, Q02, Q03, Q04, Q05, Q07). Scored as Correct, Partial, or Incorrect based on numerical keyword matches and calculator outputs.
- **Temporal Correctness ($n=14$)**: Evaluated over the 14 queries with explicit quarter constraints (`required_quarters`). Scored as Correct if the target quarter (e.g., Q4) is accurately identified.

### 3.4 Citation Correctness ($n=17$)
- **Denominator ($n=17$)**: Represents the 17 answerable queries where gold citations are defined.
- **Fully Correct**: All gold source documents appear in the cited source set ($\text{Gold} \subseteq \text{Cited}$).
- **Partially Correct**: At least one gold source is cited, but not all ($\text{Gold} \cap \text{Cited} \ne \emptyset$ and $\text{Gold} \not\subseteq \text{Cited}$).
- **Incorrect**: None of the gold sources are cited ($\text{Gold} \cap \text{Cited} = \emptyset$).

---

## 4. System Configurations

### Configuration V0: Naive Baseline (as documented in `00_v0_baseline_rag.ipynb`)
- **Document Ingestion**: PyPDFLoader, character-based recursive text chunking (chunk size 1200, overlap 200).
- **Indexing & Vector Store**: ChromaDB with `BAAI/bge-small-en-v1.5` embeddings (384-d).
- **Retrieval**: Dense similarity search only ($k=20$).
- **Reranker**: FlashRank (`ms-marco-TinyBERT-L-2-v2`), selecting top $k=4$.
- **Reasoning & Synthesis**: LangChain prompt template invoking Groq LLM at temperature 0.0. No calculator, no evidence verification.
- **Abstention**: Purely prompt-instruction driven.

### Configuration V1: Evidence-Grounded Hybrid Framework
- **Document Ingestion**: Docling parser with RapidOCR ONNX backend, extracting structured evidence objects and markdown tables.
- **Storage & Vector Store**: PostgreSQL with `pgvector` HNSW index over 955 chunks.
- **Hybrid Retrieval**:
  - Dense semantic retrieval via pgvector ($k=20$).
  - Lexical retrieval via in-memory BM25Okapi ($k=20$).
  - Fusion via Reciprocal Rank Fusion (RRF, $k=60$).
- **Reranker & Diversification**:
  - Cross-Encoder reranker (`cross-encoder/ms-marco-MiniLM-L-6-v2`), top candidates.
  - Maximal Marginal Relevance (MMR, $\lambda=0.6$) for semantic diversity.
- **Context Expansion**: Parent-child and section superchunk reconstruction.
- **Reasoning**:
  - Structured numerical routing to deterministic `PythonCalculator`.
  - Evidence-grounded generation via Groq `llama-3.3-70b-versatile` ($T=0.0$).
- **Validation & Recovery**:
  - `EvidenceValidator` checking claim alignment, numerical consistency, and citations.
  - Bounded retry (`MAX_ATTEMPTS=1`) on validation failure.
  - `AbstentionPolicy` enforcing principled abstention when evidence is insufficient.
- **Ablation Flags Available in Codebase**:
  - `enable_bm25`: boolean flag controlling hybrid retrieval vs dense-only.
  - `enable_reranker`: boolean flag toggling cross-encoder reranking.
  - `enable_calculator`: boolean flag controlling deterministic calculator routing.
  - `enable_validator`: boolean flag controlling evidence validator and retry loop.
- **Excluded Components (Phase 2 Audit)**:
  - `Neo4j Graph Retrieval`: Excluded because local Neo4j server is offline (graceful fallback returns empty).
  - `Semantic Cache`: Excluded due to interface signature failure in Phase 2 smoke tests.
