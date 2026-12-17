# Experimental Environment & Version Audit

All versions below were queried directly from the active runtime environment, lockfiles, and database connections.

## 1. System & Runtime
- **Operating System**: Windows 10 (10.0.26200-SP0, 64-bit)
- **Python**: 3.11.9 (tags/v3.11.9:de54cf5, Apr 2 2024, 10:12:12) [MSC v.1938 64-bit AMD64]
- **Python Executable**: `D:\HACK\college\RM-IPR\Finance-Intelligent-Analyst\venv\Scripts\python.exe`
- **Node.js**: v20+ / Turbopack Next.js 16.4.0

## 2. Core Python Dependencies
- `fastapi`: 0.142.2
- `uvicorn`: 0.54.0
- `pydantic`: 2.13.5
- `psycopg`: 3.3.6
- `langchain`: 1.4.3
- `langchain-community`: 0.4.2
- `langchain-groq`: 1.1.3
- `langchain-ollama`: 1.1.0
- `chromadb`: 1.5.9
- `fastembed`: 0.8.1
- `flashrank`: 0.2.10
- `sentence-transformers`: 6.1.0
- `rank-bm25`: 0.2.2
- `pypdf`: 6.19.0
- `docling`: 2.133.0

## 3. Storage & Database Engines
- **Relational System of Record & Vector Index**: PostgreSQL 17.11 on x86_64-pc-linux-gnu, compiled by gcc (GCC) 15.2.0, 64-bit (Hosted via Supabase)
  - Vector Extension: `pgvector` enabled for 384-dimensional cosine distance (`<=>`) queries
- **Graph Database**: Neo4j (local instance at `bolt://localhost:7687` — detected as NOT RUNNING / offline in current session)

## 4. Models and Configurations
- **V0 Baseline**:
  - LLM: `qwen3:8b` via Ollama (`temperature: 0`) / `qwen/qwen3.8-27b` via Groq API
  - Dense Embedding Model: `BAAI/bge-small-en-v1.5` (dimension: 384, cosine distance)
  - Lexical Index: None (dense vector only)
  - Reranker Model: `FlashrankRerank` (`top_n: 4`)
  - Retrieval depth: `k: 20`
- **V1 Improved System**:
  - LLM: `qwen/qwen3.8-27b` via Groq API (`temperature: 0.0`, `max_tokens: 400`)
  - Dense Embedding Model: `BAAI/bge-small-en-v1.5` (dimension: 384) via `fastembed`
  - Lexical Model: `BM25Okapi` via `rank-bm25` (tokenized on PostgreSQL retrieval chunks)
  - Fusion Algorithm: Reciprocal Rank Fusion (`RRF`, `k=60`)
  - Diversity Selection: Maximal Marginal Relevance (`MMR`, `lambda=0.6`, `k=4`)
  - Cross-Encoder Reranker: `cross-encoder/ms-marco-MiniLM-L-6-v2` via `sentence-transformers`
  - Python Calculator: Deterministic mathematical execution in `DeterministicCalculator`
  - Validation: 3-stage validation in `AnswerValidator` (claim grounding, numerical equality, citation format)
