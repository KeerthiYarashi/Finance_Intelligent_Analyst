# 🔒 FINAL V1 ARCHITECTURE — FROZEN

Yes. **We freeze this architecture now.**

No V2, no V3, no additional RAG features unless a critical implementation blocker appears.

Your final project is:

> **Finance Intelligent Analyst — Multimodal, Hybrid, Evidence-Grounded Financial RAG**

---

## 1. FINAL SYSTEM ARCHITECTURE

```text
                         ┌───────────────────────┐
                         │    React Frontend     │
                         │ Chat + Upload +       │
                         │ Citations + Sources   │
                         └───────────┬───────────┘
                                     │
                                     ▼
                         ┌───────────────────────┐
                         │       FastAPI         │
                         │ API + Auth + Workspace│
                         └───────────┬───────────┘
                                     │
                                     ▼
                         ┌───────────────────────┐
                         │      LangGraph        │
                         │   Orchestration Layer │
                         └───────────┬───────────┘
                                     │
                 ┌───────────────────┴───────────────────┐
                 │                                       │
                 ▼                                       ▼
          INGESTION WORKFLOW                       QUERY WORKFLOW
```

---

# 2. INGESTION WORKFLOW — FROZEN

```text
UPLOAD
  │
  ▼
File Type Router
  │
  ├──────────── PDF ──────────────┐
  │                               │
  └──── JPG/PNG/WEBP ────────────┤
                                  ▼
                         Document/Image Parser
                                  │
                                  ▼
                         Structure Extraction
                                  │
                    ┌─────────────┼──────────────┐
                    ▼             ▼              ▼
                  Text          Tables         Charts
                    │             │              │
                    └─────────────┼──────────────┘
                                  ▼
                         Evidence Builder
                                  │
                                  ▼
                       Parent/Child Structure
                                  │
                                  ▼
                         Superchunk / Section
                                  │
              ┌───────────────────┼──────────────────┐
              ▼                   ▼                  ▼
         PostgreSQL            pgvector             BM25
       system of record      dense index        lexical index
              │
              ▼
            Neo4j
       relationship graph
```

---

# 3. SOURCE OF TRUTH

This is **very important**.

```text
Original PDF / Image
        │
        ▼
     Evidence
        │
        ├── PostgreSQL
        ├── pgvector
        ├── BM25
        └── Neo4j
```

### PostgreSQL

**System of record**

Stores:

```text
companies
workspaces
documents
pages
evidence
financial_facts
tables
charts
chunks
conversations
messages
calculations
```

### pgvector

Only:

> **semantic search index**

### BM25

Only:

> **lexical search index**

### Neo4j

Only:

> **relationship/navigation graph**

### Original files

Remain the ultimate source.

---

# 4. UNIFIED EVIDENCE OBJECT — FROZEN

Everything revolves around:

```json
{
  "evidence_id": "ev_123",
  "company_id": "msft",
  "workspace_id": "workspace_01",
  "document_id": "doc_2026_q4",
  "page_id": "page_07",

  "source_file": "Microsoft_Q4_FY26.pdf",
  "source_type": "pdf",

  "page": 7,
  "section": "Financial Results",

  "element_type": "table",

  "content": "...",

  "structured_data": {},

  "caption": "...",

  "image_path": null,

  "parent_evidence_id": null,

  "previous_evidence_id": null,
  "next_evidence_id": null,

  "provenance": {}
}
```

### Absolute rule

> **Every vector, BM25 result, financial fact, graph relationship, calculation and citation must eventually trace back to `evidence_id`.**

This gives you:

```text
Answer
 ↓
Citation
 ↓
Evidence
 ↓
Page
 ↓
Document
 ↓
Original PDF/Image
```

---

# 5. PARENT / CHILD + SUPERCHUNK ARCHITECTURE

Frozen structure:

```text
DOCUMENT
│
├── SUPERCHUNK / SECTION
│      │
│      ├── Parent Evidence
│      │       │
│      │       ├── Child Chunk
│      │       ├── Child Chunk
│      │       ├── Table
│      │       └── Chart
│      │
│      └── ...
│
├── SUPERCHUNK / SECTION
│      └── ...
│
└── ...
```

### Retrieval

Search small children.

Then reconstruct context:

```text
Child
 ↓
Parent
 ↓
Neighbor
 ↓
Relevant table/chart
```

This prevents the classic problem:

> small chunk = precise retrieval but insufficient context.

---

# 6. FINANCIAL FACTS — FROZEN

Numerical financial information gets structured representation.

```json
{
  "fact_id": "fact_001",
  "company_id": "msft",
  "metric": "revenue",
  "period": "FY2026-Q4",
  "value": 90007,
  "unit": "USD_MILLION",
  "comparison_period": "FY2025-Q4",
  "comparison_value": 76441,
  "evidence_id": "ev_123"
}
```

This allows:

```text
What was revenue?
       ↓
SQL / evidence

Which quarter had highest revenue?
       ↓
SQL

Compare Q1 and Q4
       ↓
SQL + evidence

Calculate growth
       ↓
Python
```

---

# 7. NEO4J GRAPH — FROZEN

Neo4j is **not the answer generator**.

It navigates relationships.

Example:

```text
Company
   │
   └── HAS_PERIOD
          │
          ▼
       FY2026-Q4
          │
          ├── HAS_METRIC → Revenue
          │                    │
          │                    ▼
          │                 Evidence
          │
          └── HAS_SEGMENT → Intelligent Cloud
```

Graph can answer:

```text
Which period?
Which metric?
Which segment?
Which relationship?
Which evidence?
```

Then actual evidence is retrieved.

### Rule

```text
Neo4j
  ↓
evidence_id
  ↓
Evidence Layer
  ↓
LLM
```

Not:

```text
Neo4j
 ↓
LLM
```

---

# 8. FINAL QUERY PIPELINE

This is the most important frozen pipeline.

```text
USER QUERY
    │
    ▼
Semantic Cache
    │
    ├── HIT ───────────────► Validated Cached Answer
    │
    └── MISS
         │
         ▼
Conversation Memory
         │
         ▼
Query Analyzer
         │
         ▼
Conditional Query Rewriting
         │
         ▼
Query Router
         │
    ┌────┼───────────┐
    │    │           │
    ▼    ▼           ▼
  Neo4j Dense       BM25
  Graph  Search     Search
    │    │           │
    └────┼───────────┘
         ▼
        RRF
         │
         ▼
        MMR
         │
         ▼
 Cross-Encoder Reranker
         │
         ▼
Parent/Child Expansion
         │
         ▼
Superchunk / Neighbor Context
         │
         ▼
Context Builder
         │
    ┌────┴────────────┐
    ▼                 ▼
Financial         Normal/
Reasoning         Visual RAG
    │                 │
    ▼                 ▼
Calculator          LLM/VLM
    │                 │
    └───────┬─────────┘
            ▼
        Answer Generator
            │
            ▼
          Validator
            │
      ┌─────┴─────┐
      │           │
     PASS        FAIL
      │           │
      ▼           ▼
   Response   Targeted Retrieval
                  │
                  └──► Regenerate
```

---

# 9. QUERY REWRITING — FROZEN RULE

Not every query is rewritten.

```text
Query Analyzer
     │
     ├── Clear → Original Query
     │
     └── Ambiguous/follow-up
                 ↓
             Rewrite
```

Example:

```text
User:
What was Q4 revenue?

User:
What about Q3?
```

becomes:

```text
What was Microsoft's Q3 FY2026 revenue?
```

---

# 10. HYBRID RETRIEVAL — FROZEN

```text
                 Query
                   │
          ┌────────┴────────┐
          ▼                 ▼
       Dense               BM25
      pgvector           lexical
          │                 │
          └────────┬────────┘
                   ▼
                  RRF
                   │
                   ▼
                  MMR
                   │
                   ▼
            Cross Encoder
                   │
                   ▼
                Top-K
```

### Why?

Dense:

> semantic meaning

BM25:

> exact financial terms/numbers

RRF:

> combines them

MMR:

> reduces redundant evidence

Cross encoder:

> final relevance ranking

---

# 11. NUMERICAL REASONING — FROZEN

LLM does **not** perform financial calculations.

Example:

```text
Evidence

Q4 FY26 = 90,007
Q4 FY25 = 76,441

        ↓

Python Calculator

(90007 - 76441) / 76441 × 100

        ↓

17.77%

        ↓

LLM explanation
```

Calculator output:

```json
{
  "result": 17.77,
  "unit": "percent",
  "formula": "(90007 - 76441) / 76441 * 100",
  "source_evidence_ids": [
    "ev_401",
    "ev_402"
  ]
}
```

---

# 12. MULTIMODAL — FROZEN

Supported:

```text
PDF
JPG
JPEG
PNG
WEBP
```

PDF:

```text
PDF
 ↓
Layout-aware parser
 ↓
Text
Tables
Charts
Figures
```

Image:

```text
IMAGE
 ↓
OCR / VLM
 ↓
Text / Table / Chart
```

Charts retain:

```text
original image
+
description
+
page
+
document
+
evidence_id
```

You don't need ColPali or complicated visual embeddings for this final version.

---

# 13. VALIDATOR — FROZEN

Before an answer reaches the user:

```text
LLM Answer
    │
    ▼
Validator
    │
    ├── Claim supported?
    ├── Number correct?
    ├── Unit correct?
    ├── Quarter correct?
    ├── Citation correct?
    └── Calculation correct?
```

Example:

```text
Evidence:
$90,007M

Answer:
$95,000M

       ↓

FAIL
```

Then:

```text
Targeted Retrieval
       ↓
Regenerate
       ↓
Validate
```

---

# 14. SEMANTIC CACHE — FROZEN

Cache is scoped by:

```text
workspace
+
company
+
document version
+
query
```

Cached object:

```json
{
  "query": "...",
  "answer": "...",
  "evidence_ids": [
    "ev_123",
    "ev_456"
  ],
  "document_version": "v4"
}
```

If document changes:

```text
v4 → v5
```

old cache becomes invalid.

---

# 15. CONVERSATION MEMORY — FROZEN

Keep it separate from company knowledge.

```text
Conversation Memory
       ≠
Company Knowledge
```

Example:

```text
User:
What was Q4 revenue?

Assistant:
$90,007M.

User:
What about Q3?
```

Memory supplies:

```text
company = Microsoft
metric = revenue
fiscal year = FY2026
```

Then retrieval finds Q3 evidence.

---

# 16. LANGGRAPH — FROZEN ROLE

LangGraph is the **orchestrator**.

It does NOT become:

❌ source of truth
❌ database
❌ knowledge graph
❌ autonomous agent swarm

It manages:

```text
query
 ↓
analyze
 ↓
route
 ↓
retrieve
 ↓
reason
 ↓
generate
 ↓
validate
 ↓
retry if necessary
```

Recommended nodes:

```text
load_memory
query_analyzer
query_rewriter
query_router
graph_retrieval
hybrid_retrieval
rrf
mmr
reranker
context_builder
financial_reasoning
calculator
answer_generator
validator
targeted_retrieval
save_memory
cache
```

---

# 17. FINAL TECHNOLOGY STACK

| Layer            | Technology                             |
| ---------------- | -------------------------------------- |
| Frontend         | React                                  |
| API              | FastAPI                                |
| Workflow         | LangGraph                              |
| Document parsing | Docling / appropriate image processing |
| Embeddings       | BGE                                    |
| Vector DB        | PostgreSQL + pgvector                  |
| Lexical search   | BM25                                   |
| Fusion           | RRF                                    |
| Diversity        | MMR                                    |
| Reranking        | Cross-encoder / BGE reranker           |
| Graph            | Neo4j                                  |
| Structured facts | PostgreSQL                             |
| Calculations     | Python                                 |
| LLM              | Your selected provider/model           |
| Vision           | VLM when required                      |
| Cache            | Semantic cache                         |
| Memory           | PostgreSQL-backed conversation memory  |
| Files            | Original document/object storage       |
| Frontend API     | FastAPI                                |

---

# 🔒 FINAL FREEZE RULE

From this point:

### We DO NOT add:

* ❌ another vector database
* ❌ another graph database
* ❌ another embedding model just for novelty
* ❌ multi-agent swarm
* ❌ ColPali
* ❌ arbitrary GraphRAG everywhere
* ❌ another RAG strategy
* ❌ V2
* ❌ V3
* ❌ random GitHub features

### We DO:

* ✅ implement this architecture
* ✅ define exact input/output contracts
* ✅ connect every component
* ✅ test every stage
* ✅ compare against your frozen V0
* ✅ evaluate retrieval
* ✅ evaluate answer correctness
* ✅ evaluate numerical correctness
* ✅ evaluate citation correctness
* ✅ measure latency
* ✅ build the actual product UI

---

## The final mental model

Remember this:

> **Original files = Source**
>
> **PostgreSQL = System of Record**
>
> **Evidence = Grounding Unit**
>
> **Superchunks = Document Structure**
>
> **Parent/Child = Context Retrieval**
>
> **pgvector = Semantic Search**
>
> **BM25 = Exact Search**
>
> **RRF = Fusion**
>
> **MMR = Diversity**
>
> **Cross Encoder = Final Ranking**
>
> **Neo4j = Relationship Navigation**
>
> **Python = Financial Calculation**
>
> **LLM/VLM = Interpretation**
>
> **Validator = Trust**
>
> **Semantic Cache = Performance**
>
> **Conversation Memory = Follow-up Context**
>
> **LangGraph = Orchestration**

**🔒 V1 ARCHITECTURE IS NOW FROZEN.**
