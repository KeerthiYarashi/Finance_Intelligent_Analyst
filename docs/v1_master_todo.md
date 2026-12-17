# 🔒 FINANCE INTELLIGENT ANALYST — V1 MASTER TODO

## PHASE 0 — Freeze and safety

### Step 0.1 — Freeze V0

Do not modify:

```text
notebooks/00_v0_baseline_rag.ipynb
results/v0/
finance-rag/ingest.py
finance-rag/rag.py
finance-rag/api/main.py
```

We treat V0 as historical baseline.

**Checkpoint:** V0 can still be reproduced/read independently.

---

### Step 0.2 — Create V1 workspace

Only initially create:

```text
notebooks/
├── 00_v0_baseline_rag.ipynb
└── 01_v1_financial_rag.ipynb
```

and eventually:

```text
data/
├── raw/
│   └── v1/
├── processed/
└── manifests/
```

Don't create the entire backend yet.

---

# PHASE 1 — DATASET

This is our **first real task**.

## Step 1.1 — Select company

Choose the first company for V1.

Recommended:

```text
1 company
```

rather than multiple companies initially.

Why?

Because we need to debug:

```text
quarter
→ metric
→ segment
→ evidence
→ graph
→ calculation
```

without adding company-level complexity.

---

## Step 1.2 — Collect quarterly reports

Target:

```text
FY2025 Q1
FY2025 Q2
FY2025 Q3
FY2025 Q4

FY2026 Q1
FY2026 Q2
FY2026 Q3
FY2026 Q4
```

Prefer official earnings/financial-results documents.

---

## Step 1.3 — Collect annual reports

Target:

```text
FY2025 Annual Report
FY2026 Annual Report
```

where available.

---

## Step 1.4 — Collect presentations

Target:

```text
FY2025 Investor Presentation
FY2026 Investor Presentation
```

where available.

These help test charts and visual evidence.

---

## Step 1.5 — Create dataset manifest

Example:

```text
document_id
company_id
company_name
fiscal_year
quarter
period_end
document_type
filename
source_url
retrieved_at
sha256
```

### CHECKPOINT

Every document must:

* open correctly
* have correct metadata
* have no duplicate
* belong to the correct company/period
* have a known source

**Do not proceed until this passes.**

---

# PHASE 2 — DATASET INSPECTION

Before implementing RAG, manually inspect the documents.

For each document check:

```text
✓ normal text
✓ financial tables
✓ numbers
✓ charts
✓ figures
✓ sections
✓ page numbers
✓ segment information
✓ period information
```

We need to know what our parser will actually encounter.

---

# PHASE 3 — V1 NOTEBOOK FOUNDATION

Create:

```text
notebooks/01_v1_financial_rag.ipynb
```

Notebook sections:

```text
1. Configuration
2. Dataset
3. Document parsing
4. Evidence
5. Hierarchy
6. Financial facts
7. Retrieval
8. Graph
9. Query understanding
10. Reasoning
11. Generation
12. Validation
13. Memory
14. Cache
15. Complete pipeline
16. Evaluation
```

But we implement **one section at a time**.

---

# PHASE 4 — DOCUMENT INGESTION

## Step 4.1 — File router

Input:

```text
PDF / JPG / JPEG / PNG / WEBP
```

Output:

```text
document_type
parser_to_use
```

Test:

```text
PDF → PDF parser
PNG → image parser
```

---

## Step 4.2 — Parse documents

Extract:

```text
pages
text
tables
images
charts
metadata
```

Do not immediately chunk everything.

First preserve the original structure.

---

# PHASE 5 — EVIDENCE LAYER

This is one of the most important stages.

Create the unified:

```text
Evidence
```

object.

Every evidence item must contain:

```text
evidence_id
company_id
workspace_id
document_id
page_id
source_file
page
section
element_type
content
structured_data
parent_evidence_id
previous_evidence_id
next_evidence_id
provenance
```

### CHECKPOINT

For every evidence item:

```text
evidence
 ↓
page
 ↓
document
 ↓
original file
```

must work.

---

# PHASE 6 — DOCUMENT HIERARCHY

Build:

```text
Document
 ↓
Section / Superchunk
 ↓
Parent
 ↓
Child
 ↓
Table / Chart
```

Search will happen on children.

Context will be reconstructed from parents/neighbors.

### CHECKPOINT

Given a child evidence ID, we must be able to find:

```text
parent
section
neighbor
page
document
```

---

# PHASE 7 — FINANCIAL FACTS

Extract structured facts:

```text
metric
value
unit
period
comparison period
comparison value
evidence_id
```

Example:

```text
Revenue
90,007
USD_MILLION
FY2026-Q4
FY2025-Q4
76,441
ev_123
```

### CHECKPOINT

Manually verify a sample of extracted facts against the source PDF.

**No calculation should happen before this passes.**

---

# PHASE 8 — DATABASE FOUNDATION

Now introduce PostgreSQL/Supabase.

Your friend can prepare the database while you're doing the notebook.

Tables eventually include:

```text
companies
workspaces
documents
pages
evidence
chunks
financial_facts
tables
charts
conversations
messages
calculations
```

Then:

```text
PostgreSQL = system of record
```

### CHECKPOINT

Insert:

```text
document
evidence
financial fact
```

and retrieve them correctly.

---

# PHASE 9 — VECTOR SEARCH

Create embeddings for the appropriate child evidence/chunks.

Store in:

```text
PostgreSQL + pgvector
```

Test:

```text
query
 ↓
embedding
 ↓
similarity search
 ↓
evidence IDs
```

### CHECKPOINT

No:

```text
missing vectors
duplicate IDs
stale index
wrong company
wrong document
```

---

# PHASE 10 — BM25

Build lexical retrieval.

Test queries containing:

```text
exact metric
exact quarter
exact segment
exact number
```

Example:

```text
"FY2026 Q4 revenue"
```

### CHECKPOINT

BM25 returns relevant evidence IDs.

---

# PHASE 11 — HYBRID RETRIEVAL

Implement:

```text
Dense
+
BM25
 ↓
RRF
 ↓
MMR
 ↓
Cross Encoder
```

Do **not** add other retrieval techniques.

Measure:

```text
Recall@K
MRR
ranking quality
latency
```

### CHECKPOINT

Compare:

```text
Dense
BM25
Dense + BM25
Dense + BM25 + RRF
+ MMR
+ reranker
```

This tells us whether every frozen component actually helps.

---

# PHASE 12 — NEO4J

Build the graph from structured/evidence data.

Example:

```text
Company
 ↓
Period
 ↓
Metric
 ↓
Evidence
```

and:

```text
Company
 ↓
Period
 ↓
Segment
 ↓
Metric
 ↓
Evidence
```

Neo4j returns:

```text
evidence_id
```

not the final answer.

### CHECKPOINT

Test:

```text
Q3 → revenue → evidence
Q4 → revenue → evidence
segment → metric → evidence
```

---

# PHASE 13 — QUERY UNDERSTANDING

Implement:

```text
Query Analyzer
```

It identifies things such as:

```text
company
metric
period
segment
intent
requires_calculation
requires_graph
requires_visual
is_followup
```

---

# PHASE 14 — CONDITIONAL QUERY REWRITING

Only rewrite:

```text
ambiguous/follow-up queries
```

Example:

```text
What was Q4 revenue?

What about Q3?
```

becomes:

```text
What was Microsoft's Q3 FY2026 revenue?
```

Clear questions remain unchanged.

---

# PHASE 15 — QUERY ROUTER

Determine whether the query needs:

```text
graph
dense
BM25
financial facts
visual evidence
calculator
```

Potentially multiple routes.

---

# PHASE 16 — CONTEXT BUILDER

Combine:

```text
retrieved child
 ↓
parent
 ↓
neighbor
 ↓
superchunk
 ↓
table/chart when relevant
```

Output:

```text
grounded context
+
evidence IDs
```

This is what eventually goes to the LLM.

---

# PHASE 17 — FINANCIAL REASONING

If question requires calculation:

```text
Evidence
 ↓
financial facts
 ↓
Python calculator
 ↓
calculation result
 ↓
evidence IDs
```

Example:

```text
growth =
(Q4 FY26 - Q4 FY25)
/
Q4 FY25
× 100
```

LLM does not calculate.

---

# PHASE 18 — LLM / VLM

Normal financial question:

```text
LLM
```

Visual question:

```text
VLM
```

The model receives:

```text
question
+
conversation context
+
grounded evidence
+
calculation result
```

and produces a structured answer.

---

# PHASE 19 — CITATIONS

Answer must connect:

```text
claim
 ↓
evidence_id
 ↓
page
 ↓
document
```

Example:

```text
Microsoft's Q4 revenue was $90,007M.
[Microsoft FY2026 Q4, p.7]
```

No unsupported citation.

---

# PHASE 20 — VALIDATOR

Validate:

```text
✓ claims
✓ numbers
✓ units
✓ periods
✓ citations
✓ calculations
```

If:

```text
PASS
```

return answer.

If:

```text
FAIL
```

then:

```text
targeted retrieval
 ↓
regenerate
 ↓
validate again
```

---

# PHASE 21 — CONVERSATION MEMORY

Test:

```text
User:
What was Q4 revenue?

Assistant:
...

User:
What about Q3?

Assistant:
...
```

Memory provides conversational context.

It does **not** replace retrieval.

---

# PHASE 22 — SEMANTIC CACHE

Test:

```text
Question 1
 ↓
full pipeline
 ↓
validated answer
 ↓
cache
```

Then:

```text
same question
 ↓
cache hit
 ↓
validated answer
```

Cache must be scoped to:

```text
workspace
company
document version
query
```

---

# PHASE 23 — COMPLETE `ask()` PIPELINE

Everything becomes one callable pipeline:

```python
result = finance_rag.ask(
    question="What was Microsoft's Q4 FY2026 revenue?"
)
```

Expected result:

```text
answer
citations
evidence
calculation
validation
retrieval information
```

Then test:

```python
result = finance_rag.ask(
    question="What about Q3?"
)
```

---

# PHASE 24 — EVALUATION

Create a proper evaluation dataset.

Categories:

```text
1. Direct fact
2. Exact number
3. Table
4. Cross-quarter
5. Comparison
6. Calculation
7. Segment
8. Chart
9. Follow-up
10. Ambiguous query
11. Unsupported question
```

Measure:

```text
Retrieval
├── Recall@K
├── MRR
└── ranking

Answer
├── correctness
├── completeness
└── abstention

Numerical
├── numeric correctness
└── formula correctness

Citation
├── evidence correctness
└── page correctness

System
└── latency
```

---

# PHASE 25 — COMPARE WITH V0

Only now compare:

```text
V0
vs
V1
```

Important:

**V0 is not modified.**

We compare the frozen results with V1.

---

# PHASE 26 — FREEZE THE RAG PIPELINE

When:

```text
Dataset ✓
Evidence ✓
Facts ✓
Retrieval ✓
Graph ✓
Calculator ✓
Generation ✓
Validator ✓
Memory ✓
Cache ✓
Evaluation ✓
```

then:

> 🔒 **V1 RAG PIPELINE FROZEN**

---

# PHASE 27 — ONLY THEN BUILD APPLICATION

Now we extract the proven notebook code into:

```text
finance-rag/
```

and build:

```text
LangGraph
 ↓
FastAPI
 ↓
React
```

Then API testing.

Then frontend integration.

Then end-to-end testing.

---

# PHASE 28 — PRODUCTION TESTING

Test every feature through the actual application:

```text
Upload PDF
     ↓
Ingestion
     ↓
Database
     ↓
Graph
     ↓
Chat
     ↓
Retrieval
     ↓
Calculation
     ↓
Citation
     ↓
Validation
     ↓
Frontend
```

Also test failures:

```text
bad PDF
duplicate PDF
unsupported file
LLM failure
database failure
Neo4j failure
embedding failure
invalid calculation
unsupported question
wrong citation
follow-up question
```

---

# PHASE 29 — FINAL PRODUCT

Only after all of that:

```text
React
  ↓
FastAPI
  ↓
LangGraph
  ↓
V1 RAG
  ↓
PostgreSQL
pgvector
Neo4j
LLM
```

Then:

```text
README
documentation
screenshots
demo
deployment
final evaluation
paper/report
```
