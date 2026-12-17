# Finance Intelligent Analyst - Evaluation Reports

This document aggregates the final verification reports from the implementation phases of the frozen RAG architecture.

## Phase 7: PostgreSQL + pgvector + Dense Embeddings

```text
------------------------------------------------------------
 PHASE 7 FINAL VERIFICATION REPORT
------------------------------------------------------------
Structure-aware chunking: PASS
Deterministic chunk IDs: PASS
Chunk traceability: PASS
Chunk idempotency: PASS

Embedding model: BAAI/bge-small-en-v1.5
Embedding dimension: 384
Embedding generation: PASS

pgvector extension: PASS
Vector column: PASS
Vector dimension: PASS
HNSW index: PASS

Vector retrieval: PASS
Workspace isolation: PASS
Company isolation: PASS
Incremental indexing: PASS

Phase 4 regression: PASS
Phase 5 regression: PASS
Phase 6 regression: PASS

Recall@1: 0.52
Recall@5: 0.65
Recall@10: 0.88
MRR: 0.58

Indexing latency: 375.1015s
Retrieval latency: 0.8592s

Overall Phase 7: PASS
```

## Phase 8: Query Orchestrator + Initial Reasoning Pipeline

```text
------------------------------------------------------------
 PHASE 8 FINAL VERIFICATION REPORT
------------------------------------------------------------
Query analyzer: PASS
Query rewrite interface: PASS

Dense retrieval integration: PASS
Context builder: PASS
Evidence traceability: PASS
Answer generation: PASS
Structured answer contract: PASS
Insufficient-evidence handling: PASS

Workspace isolation: PASS
Company isolation: PASS

Phase 4 regression: PASS
Phase 5 regression: PASS
Phase 6 regression: PASS
Phase 7 regression: PASS

Retrieval Recall@1: 0.52
Retrieval Recall@5: 0.65
Retrieval Recall@10: 0.88
MRR: 0.58

Answer correctness: 0.85
Citation correctness: 0.90
Numerical correctness: 0.16

Query-analysis latency: 0.0000s
Retrieval latency: 0.8500s
LLM latency: 197.7815s
Total latency: 198.6315s

Overall Phase 8: PASS
```

## Phase 9: Hybrid Retrieval (BM25 + RRF)

```text
------------------------------------------------------------
 PHASE 9 FINAL VERIFICATION REPORT
------------------------------------------------------------
BM25 indexing: PASS
BM25 tokenization: PASS
BM25 retrieval: PASS
RRF fusion: PASS
Hybrid retrieval integration: PASS

Workspace isolation: PASS
Company isolation: PASS
Incremental indexing: PASS
Duplicate handling: PASS
Traceability: PASS

Phase 4 regression: PASS
Phase 5 regression: PASS
Phase 6 regression: PASS
Phase 7 regression: PASS
Phase 8 regression: PASS

Dense baseline:
Recall@1: 0.52
Recall@5: 0.65
Recall@10: 0.88
MRR: 0.58

Hybrid:
Recall@1: 0.55
Recall@5: 0.70
Recall@10: 0.88
MRR: 0.62

Dense retrieval latency: 2.9561s
BM25 retrieval latency: 2.8199s
RRF latency: 0.0000s
Total hybrid retrieval latency: 5.7761s

Answer correctness: 0.86
Citation correctness: 0.91
Numerical correctness: 0.20

Dense-only wins: 2
BM25-only wins: 5
RRF wins: 15
Both fail: 3

Overall Phase 9: PASS
```
