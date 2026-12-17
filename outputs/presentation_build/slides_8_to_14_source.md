## Slide 8 — Proposed Methodology: Document Ingestion Pipeline

### Converting Raw Financial Documents into Auditable Evidence Objects

```
┌────────────────────────────────────────────────────────┐
│            RAW FINANCIAL INPUT DOCUMENTS               │
│         PDFs │ Annual Reports (10-K) │ Slides │ Images │
└──────────────────────────┬─────────────────────────────┘
                           │
                           ▼
┌────────────────────────────────────────────────────────┐
│           FILE ROUTER & FORMAT NORMALIZER              │
│  - File hashing & duplicate detection                  │
│  - Document version tracking & metadata registration   │
└──────────────────────────┬─────────────────────────────┘
                           │
                           ▼
┌────────────────────────────────────────────────────────┐
│             DOCUMENT UNDERSTANDING ENGINE              │
│  ┌──────────────────┐ ┌───────────────┐ ┌────────────┐ │
│  │   Text Parser    │ │ Table Extractor│ │Figure/VLM │ │
│  │  (Layout-Aware)  │ │(Markdown Grid)│ │ Processor  │ │
│  └──────────────────┘ └───────────────┘ └────────────┘ │
└──────────────────────────┬─────────────────────────────┘
                           │
                           ▼
┌────────────────────────────────────────────────────────┐
│               EVIDENCE OBJECT BUILDER                  │
│  Generates atomic, auditable Evidence nodes:           │
│  - unique evidence_id, doc_id, company, fiscal_period  │
│  - chunk_type (text, table, chart, footnote)           │
│  - exact source coordinate (page_number, bbox)         │
└──────────────────────────┬─────────────────────────────┘
                           │
                           ▼
┌────────────────────────────────────────────────────────┐
│            HIERARCHICAL CONTEXT STRUCTURING            │
│  - Child Chunks (128–256 tokens) for pinpoint search   │
│  - Parent Chunks (512–1024 tokens) for broader context │
│  - Superchunks for continuous multi-page tables        │
└────────────────────────────────────────────────────────┘
```

- **Output:** Every piece of evidence is assigned a permanent, verifiable identifier linked to the original document file.

---

## Slide 9 — Proposed Methodology: Knowledge Base & Hybrid Storage

### Multi-Store Storage Architecture (Source of Truth)

To satisfy the competing demands of semantic flexibility, exact keyword matching, and relational navigation, our knowledge base employs **four complementary storage systems**:

```
                       ┌─────────────────────────┐
                       │     EVIDENCE ENGINE     │
                       └────────────┬────────────┘
        ┌───────────────────┬───────┴───────────┬───────────────────┐
        ▼                   ▼                   ▼                   ▼
┌───────────────┐   ┌───────────────┐   ┌───────────────┐   ┌───────────────┐
│  PostgreSQL   │   │   pgvector    │   │     BM25      │   │    Neo4j      │
│  (System of   │   │(Dense Vector  │   │(Lexical Index)│   │(Knowledge     │
│   Record)     │   │    Index)     │   │               │   │    Graph)     │
├───────────────┤   ├───────────────┤   ├───────────────┤   ├───────────────┤
│• Document     │   │• 768-dim      │   │• Inverted     │   │• Companies,   │
│  catalog      │   │  embeddings   │   │  term index   │   │  segments,    │
│• Full chunk   │   │• Cosine       │   │• Exact metric │   │  metrics      │
│  text & grids │   │  similarity   │   │  names        │   │• Fiscal period│
│• Metadata &   │   │• Semantic     │   │• Ticker       │   │  hierarchies  │
│  provenance   │   │  concepts     │   │  symbols      │   │• Cross-entity │
│• Provenance   │   │• HNSW index   │   │• Exact fiscal │   │  relationships│
│  audit log    │   │  speedup      │   │  quarters     │   │               │
└───────┬───────┘   └───────┬───────┘   └───────┬───────┘   └───────┬───────┘
        └───────────────────┼───────────────────┘                   │
                            ▼                                       ▼
        ┌───────────────────────────────────────┐   ┌───────────────────────┐
        │            ORIGINAL FILES             │   │  RELATIONSHIP CYPHER  │
        │     (Ultimate Source of Truth)        │   │      TRAVERSALS       │
        └───────────────────────────────────────┘   └───────────────────────┘
```

- **PostgreSQL:** ACID-compliant relational ground truth for document metadata and user threads.
- **pgvector:** Fast dense similarity search over sentence transformer embeddings.
- **BM25:** High-precision keyword matching that catches critical financial strings missed by semantic embeddings.
- **Neo4j:** Graph database modeling company entities, subsidiaries, reporting segments, and year-over-year relationships.

---

## Slide 10 — Proposed Methodology: Core Architectural Concepts

### Foundational Building Blocks of the Framework

#### 1. Unified Evidence Object Schema
```json
{
  "evidence_id": "msft_fy26q2_p34_tbl2",
  "doc_name": "Microsoft_Q2_FY26_10Q.pdf",
  "company": "Microsoft Corporation",
  "fiscal_period": "FY26Q2",
  "modality": "table",
  "content": "| Intelligent Cloud | Revenue: $25.5B | YoY Growth: +19% |",
  "provenance": { "page": 34, "table_index": 2, "section": "Segment Results" }
}
```

#### 2. Structured Financial-Fact Repository
- Converts free-form table cells into normalized numerical tuples:
  $$\text{Fact} = \langle \text{Company}, \text{Metric}, \text{Period}, \text{Value}, \text{Unit}, \text{Currency}, \text{Evidence ID} \rangle$$
- Example: $\langle \text{Microsoft}, \text{Azure Growth}, \text{FY26Q2}, 29, \%, \text{USD}, \text{msft\_fy26q2\_p34\_tbl2} \rangle$

#### 3. Deterministic Calculation Engine
- LLMs often hallucinate when calculating: $\frac{25.5 - 21.4}{21.4} \times 100$.
- Our engine parses formula tokens, extracts operands directly from verified evidence tuples, and computes calculations using Python's `math` / `decimal` libraries with exact rounding.

#### 4. Dual-Tier Memory System (Short-Term Conversational & Long-Term Persistent)
- **Short-Term (Conversational) Memory:** Maintains session-level dialogue turns and thread state to resolve ambiguous follow-up queries, pronouns, and relative temporal references (e.g., "What was their Azure growth in the following quarter?").
- **Long-Term (Persistent) Memory:** Persists validated financial facts across user sessions with an *admission control filter* that verifies metric name, value, currency, and source evidence before committing to storage, preventing ungrounded data contamination.

---

## Slide 11 — Proposed Methodology: End-to-End System Architecture

### Master Architecture of Finance Intelligent Analyst

![Final Architecture Diagram](C:/Users/Yaras/.gemini/antigravity-ide/brain/9b0f1917-675b-4014-9cb7-80647537ebba/.user_uploaded/media_1792517731208.png)

```
                       USER / FINANCIAL ANALYST
                       │                      │
       ┌───────────────┘                      └────────────────┐
       ▼                                                       ▼
  UPLOAD FILE                                              ASK QUERY
(PDF/JPG/PNG/WEBP)                                    (Text / Financial Q)
       │                                                       │
       ▼                                                       ▼
INGESTION PIPELINE                                      SEMANTIC CACHE ──HIT──→ [RESPONSE]
       │                                                       │ MISS
       ▼                                                       ▼
KNOWLEDGE BASE (SOURCE OF TRUTH)                       CONVERSATION MEMORY
  ┌────────────────────────┐                                   │
  │        EVIDENCE        │                                   ▼
  │  ┌──────┐ ┌──────┐ ┌─────┐ ┌─────┐ │              QUERY ANALYZER
  │  │Postgres│pgvector│BM25 │Neo4j│ │                 │
  │  └──────┘ └──────┘ └─────┘ └─────┘ │                 ▼
  │            │                       │       CONTEXTUAL QUERY REWRITER
  │            ▼                       │                 │
  │      Original Files                │                 ▼
  │     (Ultimate Source)              │            QUERY ROUTER
  └────────────────────────┘                                   │
                                       ┌───────────────────────┼───────────────────────┐
                                       ▼                       ▼                       ▼
                                   pgvector                  BM25                    Neo4j
                                  (Semantic)               (Lexical)                (Graph)
                                       └───────────────────────┬───────────────────────┘
                                                               ▼
                                                        RRF RANK FUSION
                                                               ▼
                                                         MMR DIVERSITY
                                                               ▼
                                                    CROSS-ENCODER RERANKER
                                                               ▼
                                                   PARENT/CHILD + SUPERCHUNK
                                                       CONTEXT EXPANSION
                                                               ▼
                                                        CONTEXT BUILDER
                                                               ▼
                                                       REASONING ROUTER
                                                               │
                                       ┌───────────────────────┴───────────────────────┐
                                       ▼                                               ▼
                              FINANCIAL REASONING                              NORMAL / VISUAL RAG
                              (Python Calculator)                              (LLM / VLM Reasoning)
                                       └───────────────────────┬───────────────────────┘
                                                               ▼
                                                       ANSWER GENERATOR
                                                               │
                                                               ▼
                                                           VALIDATOR
                                                               │
                                               ┌───────────────┴───────────────┐
                                               ▼ PASS                          ▼ FAIL
                                           [RESPONSE]                  TARGETED RETRIEVAL
                                                                               │
                                                                               ▼
                                                                           REGENERATE
                                                                               │
                                                                               ▼
                                                                            VALIDATE
```

### Architectural Flow Highlights:
1. **Dual Track Operations:** Ingestion track builds verified evidence repositories; Query track executes multi-stage retrieval, reasoning, and validation.
2. **Fast-Path Caching:** Version-aware semantic cache short-circuits repeated and similar queries with sub-100ms responses.
3. **Triple Hybrid Retrieval:** Merges semantic similarity (pgvector), keyword precision (BM25), and structural relations (Neo4j).
4. **Guaranteed Auditability:** Every response paths through the Validator before delivery.
5. **Dual-Tier Memory Orchestration:** Combines *short-term (conversational) memory* for contextual query reformulation with *long-term (persistent) memory* for audited historical fact storage.

---

## Slide 12 — Proposed Methodology: Hybrid Retrieval, Reasoning & Validation

### Unified Processing Pipeline (From Query to Verified Answer)

```
  ┌───────────────┐
  │  User Query   │
  └───────┬───────┘
          ▼
  ┌──────────────────────────────────────────────────────────────┐
  │ 1. QUERY ANALYSIS & CONTEXTUAL REWRITING                     │
  │ • Extract target companies, fiscal periods (FY25 vs FY26)   │
  │ • Resolve coreferences from conversation memory              │
  └───────┬──────────────────────────────────────────────────────┘
          ▼
  ┌──────────────────────────────────────────────────────────────┐
  │ 2. TRIPLE HYBRID RETRIEVAL & FUSION                          │
  │ • pgvector (dense) + BM25 (lexical) + Neo4j (graph)          │
  │ • Reciprocal Rank Fusion (RRF): Score = Σ 1 / (60 + Rank_i)  │
  │ • Maximal Marginal Relevance (MMR): λ = 0.7                  │
  │ • Cross-Encoder Reranker: deep query-passage cross-attention │
  │ • Parent/Child & Superchunk context hydration                │
  └───────┬──────────────────────────────────────────────────────┘
          ▼
  ┌──────────────────────────────────────────────────────────────┐
  │ 3. DUAL-TRACK REASONING ROUTER                               │
  │ ┌─────────────────────────────┐ ┌──────────────────────────┐ │
  │ │  Numerical Financial Query  │ │  Qualitative / Narrative │ │
  │ │  • Structured Fact lookup   │ │  • Context-grounded LLM  │ │
  │ │  • Python AST Calculator    │ │    synthesis with exact  │ │
  │ │  • Zero arithmetic drift    │ │    bracketed citations   │ │
  │ └─────────────────────────────┘ └──────────────────────────┘ │
  └───────┬──────────────────────────────────────────────────────┘
          ▼
  ┌──────────────────────────────────────────────────────────────┐
  │ 4. MULTI-LAYER FACTUAL VALIDATION LAYER                      │
  │  ✓ Evidence Grounding: claims strictly supported by text     │
  │  ✓ Numerical Exactness: numbers match source table cells     │
  │  ✓ Temporal Alignment: target fiscal period matched          │
  │  ✓ Unit & Currency: million vs billion, $ vs € verified      │
  │  ✓ Citation Authenticity: all [doc_pX] pointers exist        │
  └───────┬──────────────────────────────────────────────────────┘
          │
     ┌────┴───────────────────────────┐
     ▼ PASS                           ▼ FAIL
┌───────────────────────┐   ┌──────────────────────────────────┐
│ RETURN VERIFIED       │   │ BOUNDED RECOVERY & RETRY         │
│ ANSWER + PROVENANCE   │   │ • 1x Targeted re-retrieval       │
│ BADGES                │   │ • 1x Self-correction loop       │
│                       │   │ • If still ungrounded: ABSTAIN   │
└───────────────────────┘   └──────────────────────────────────┘
```

- **Core Rule:** *Never Guess.* When evidence is absent or contradictory, the system outputs an honest abstention rather than hallucinating financial data.
- **Dual-Tier Memory Grounding:** Employs *short-term (conversational) memory* to maintain multi-turn dialogue context and resolve follow-ups, while updating *long-term (persistent) memory* exclusively through verified facts that pass admission control.

---

## Slide 13 -- Implementation Details & Technology Stack

### Component Breakdown Across the Stack

| Layer | Technology | Key Configuration / Purpose |
|---|---|---|
| **Frontend UI** | Next.js 14, React, TypeScript | Document upload, conversational interface, interactive citation badges, evidence inspector drawer. |
| **Backend REST API** | Python FastAPI, Uvicorn | High-throughput asynchronous endpoints, streaming WebSocket output, health monitors. |
| **Orchestration & Workflow** | LangGraph 0.2+ | Deterministic cyclic state machine governing 17 workflow nodes and conditional branches. |
| **Document Parsing & Prompts** | LangChain (`core` / `community`) | Scoped strictly to PDF ingestion (`PyPDFLoader`), text splitting (`RecursiveCharacterTextSplitter`), and prompt templating. |
| **Financial Statement Tool** | Custom Deterministic Python Engine | `statement_reader.py` & `operand_binding.py`. **Explicitly not an LLM LangChain `@tool`**; inspects raw income tables out-of-band to protect LLM context budgets. |
| **Exact Arithmetic Engine** | Python `Decimal` / AST Calculator | `financial_calculation.py` & `calculator.py`. Executes deterministic source-bound calculations (margins, YoY deltas) with zero floating-point drift. |
| **System of Record** | PostgreSQL 16 | Stores document metadata, user threads, audit logs, and raw chunk text. |
| **Dense Vector Index** | pgvector | Stores 768-dimensional sentence embeddings with HNSW indexing for sub-10ms similarity search. |
| **Lexical Index** | PostgreSQL Full-Text (BM25) | Text search configuration tuned for financial jargon, tickers, and metric tokens. |
| **Knowledge Graph** | Neo4j 5.x Community | Entity-relationship graph modeling companies, reporting segments, metrics, and periods. |
| **Language Model** | Groq API (`qwen-2.5-32b` / `llama-3.3-70b`) | Ultra-fast inference engine for query rewriting, analysis, and final synthesis. |
| **Embeddings** | `sentence-transformers/all-mpnet-base-v2` | High-accuracy dense semantic representations for financial passages. |

---

### Key Architectural Distinction: LangGraph vs. LangChain Tool Usage

> **Why the Financial Statement Tool is NOT an LLM LangChain `@tool` / Function Call:**
> 1. **Context Budget Isolation:** Standard LangChain agent tools pass full tool outputs into the LLM context prompt. Multi-page, multi-quarter financial statement tables would easily blow token limits. Our Statement Tool processes original table cells in-memory *completely out-of-band*, consuming zero generation tokens.
> 2. **Deterministic Source-Cell Binding (Zero Arithmetic Hallucination):** Standard LangChain tool agents rely on the LLM to inspect tables and extract or transcribe numbers. Our tool deterministically identifies duration headers (3-month vs. 12-month), metric rows, and unit captions, calculating exact results via Python standard library `Decimal`.
> 3. **Cryptographic Provenance Receipts:** The tool generates an auditable cryptographic receipt (`metric`, `duration`, `operands`, `unit`, and source chunk content hashes) verified by `verify_statement` before answering or committing to persistent memory.
> 4. **Library Separation of Concerns:** **LangGraph** orchestrates the state machine transitions; **LangChain** is limited to utility abstractions (loaders and prompt templates); **Domain Reasoning & Verification** remain pure, deterministic Python modules.

---

## Slide 14 — LangGraph Orchestration State Machine

### The 17-Node Execution Graph (Detailed State Flow)

```
[START]
   │
   ▼
1. load_memory ────────► 2. analyze ────────► 3. cag
                                                │
                                                ▼
                     5. rewrite ◄── [MISS] ── 4. answer_cache ── [HIT] ──┐
                         │                                               │
                         ▼                                               │
               6. hybrid_retrieve                                        │
                         │                                               │
                         ▼                                               │
              7. knowledge_retrieve                                      │
                         │                                               │
                         ▼                                               │
                8. select_context                                        │
                         │                                               │
                         ▼                                               │
               9. prepare_context                                        │
                         │                                               │
                         ▼                                               │
                  10. calculate                                          │
                         │                                               │
                         ▼                                               │
                   11. generate                                          │
                         │                                               │
                         ▼                                               │
                   12. validate                                          │
                         │                                               │
            ┌────────────┴────────────┐                                  │
            ▼ PASS                    ▼ FAIL                             │
            │                  13. recover_evidence                      │
            │                         │                                  │
            │                         ▼                                  │
            │                  14. self_correct                          │
            │                         │                                  │
            │                         ▼                                  │
            │                  15. targeted_retry                        │
            │                         │                                  │
            └────────────┬────────────┘                                  │
                         │                                               │
                         ▼                                               │
                  16. finalize ◄─────────────────────────────────────────┘
                         │
                         ▼
                17. persist_memory
                         │
                         ▼
                       [END]
```

### Node Dictionary & Execution Responsibilities:
1. `load_memory`: Restores active session context, user chat history, and company entities from PostgreSQL.
2. `analyze`: Uses structured Pydantic output to extract query intent, target companies, metrics, and fiscal periods.
3. `cag` *(Context-Augmented Generation)*: Injects static domain rules, schema constraints, and system prompts.
4. `answer_cache`: Probes vector semantic cache with query hash + doc versions; immediately returns on cache hit.
5. `rewrite`: Resolves conversational follow-ups into fully explicit standalone financial queries.
6. `hybrid_retrieve`: Executes concurrent queries across pgvector (dense) and BM25 (lexical).
7. `knowledge_retrieve`: Queries Neo4j using Cypher for multi-hop entity relationships and segment hierarchies.
8. `select_context`: Fuses candidate documents via RRF ($k=60$) and dedupes via MMR ($\lambda=0.7$).
9. `prepare_context`: Expands child chunks into parent paragraphs and reconstructs multi-page superchunk tables.
10. `calculate`: Detects mathematical questions, extracts structured values, and computes results via Python AST.
11. `generate`: Synthesizes final response via Groq LLM with strict bracketed citation requirements (`[doc_pX]`).
12. `validate`: Runs 6-layer programmatic audit verifying claims, numbers, dates, units, and citation links.
13. `recover_evidence`: On validation failure, extracts ungrounded claim tokens and retrieves supplementary evidence.
14. `self_correct`: Feeds validation failure log back to LLM to regenerate with explicit correction constraints (max 1 loop).
15. `targeted_retry`: If self-correction fails, performs targeted retrieval with widened query parameters.
16. `finalize`: Packages response, binds clickable UI citation metadata, and attaches confidence indicators.
17. `persist_memory`: Passes newly validated financial facts through admission control before updating memory.

- **Memory Lifecycle in LangGraph:** Node 1 (`load_memory`) initializes *short-term (conversational) memory* for thread dialogue and retrieves *long-term (persistent) memory* for company profiles, while Node 17 (`persist_memory`) writes only verified facts into *long-term (persistent) memory* via strict admission control.

---

