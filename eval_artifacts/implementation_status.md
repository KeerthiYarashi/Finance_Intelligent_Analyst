# Implementation Status Matrix — Finance Intelligent Analyst

## 1. Repository Structure & Entry Points

- **V0 Baseline Entry Point**: `finance-rag/rag.py` (`answer_question`), `finance-rag/api/main.py` (`POST /ask`)
- **V1 Improved Entry Point**: `finance-rag/v1/api/main.py`, `finance-rag/v1/services/chat_service.py` (`process_chat`, `process_chat_stream`), `finance-rag/orchestration/query_orchestrator.py` (`process_query`, `process_query_stream`)
- **Frontend Entry Point**: `frontend/src/app` (Next.js 16 App Router on `http://localhost:3000`)
- **Storage Layer**: `finance-rag/storage/postgres.py` (Supabase PostgreSQL + pgvector)
- **Active Database Tables**: `documents`, `evidence`, `retrieval_chunks`, `company_memory`, `visual_evidence`, `semantic_cache`, `conversations`, `conversation_turns`
- **Missing / Unmigrated Database Tables**: `financial_facts` (`schema.sql:23-38` defined, but not present in active public schema)
- **Configuration Files**: `.env`, `finance-rag/v1/config.py`, `frontend/next.config.ts`, `finance-rag/requirements.txt`
- **Environment Flags**: `GROQ_API_KEY`, `SUPABASE_DB_URL`, `NEO4J_URI` (optional), `NEO4J_USER` (optional), `NEO4J_PASSWORD` (optional)

---

## 2. Implementation Status Matrix

| Component | Status | Evidence (File + Symbol + Lines) | Enabled by Default? | Test Coverage |
| :--- | :--- | :--- | :--- | :--- |
| **React UI** | IMPLEMENTED_AND_WIRED | `frontend/src/app/ask/page.tsx`<br>`frontend/src/components/ChatWindow.tsx:1-724`<br>`frontend/src/lib/api.ts:1-191` | Yes (`npm run dev`, port 3000) | Next.js build verification (`next build` 10/10 routes compiled) |
| **FastAPI Backend** | IMPLEMENTED_AND_WIRED | `finance-rag/v1/api/main.py:1-32`<br>`finance-rag/v1/api/routes/chat.py:1-44`<br>`finance-rag/v1/api/routes/documents.py:1-43` | Yes (`uvicorn v1.api.main:app`) | `finance-rag/v1/tests/test_api.py`<br>`finance-rag/v1/tests/test_api_live.py` |
| **LangGraph Orchestration** | IMPLEMENTED_NOT_WIRED (V1) / IMPLEMENTED_AND_WIRED (V0 only) | V0: `finance-rag/rag.py:9, 101-112`<br>V1: `finance-rag/orchestration/query_orchestrator.py:62-425` (uses pure Python class `QueryOrchestrator`, LangGraph NOT imported) | V0: Yes in `rag.py`<br>V1: No (NOT in V1 pipeline) | `scratch/test_rag.py`<br>`notebooks/00_v0_baseline_rag.ipynb` |
| **PostgreSQL System of Record** | IMPLEMENTED_AND_WIRED | `finance-rag/storage/postgres.py:15-393` | Yes (`SUPABASE_DB_URL` in `.env`) | `scratch/test_supabase_storage.py` |
| **pgvector Semantic Retrieval** | IMPLEMENTED_AND_WIRED | `finance-rag/storage/postgres.py:218-236`<br>`finance-rag/retrieval/hybrid_retriever.py:26-32` | Yes | `evaluation/v1/run_benchmark_final20.py` |
| **BM25 Lexical Retrieval** | IMPLEMENTED_AND_WIRED | `finance-rag/retrieval/bm25_retriever.py:13-85`<br>`finance-rag/retrieval/hybrid_retriever.py:36-41` | Yes | `evaluation/v1/run_benchmark_final20.py` |
| **Neo4j Relationship Navigation** | IMPLEMENTED_NOT_WIRED | `finance-rag/graph/neo4j_client.py:7-51`<br>`finance-rag/graph/graph_retriever.py:8-105` | No (Neo4j server unavailable; `is_available() == False` returns `[]`) | `scratch/test_graph_retriever.py`<br>`scratch/test_graph_builder.py` |
| **Reciprocal Rank Fusion (RRF)** | IMPLEMENTED_AND_WIRED | `finance-rag/retrieval/rrf.py:9-55`<br>`finance-rag/retrieval/hybrid_retriever.py:46` | Yes (`rrf_k=60`) | `evaluation/v1/run_benchmark_final20.py` |
| **Maximal Marginal Relevance (MMR)** | IMPLEMENTED_AND_WIRED | `finance-rag/orchestration/mmr.py:10-125`<br>`finance-rag/orchestration/query_orchestrator.py:179-188`<br>`finance-rag/v1/services/chat_service.py:79, 117` | Yes in V1 service layer (`mmr_enabled=True, mmr_lambda=0.6`) | `scratch/test_codebase.py` |
| **Cross-Encoder Reranker** | IMPLEMENTED_AND_WIRED | `finance-rag/retrieval/cross_encoder_reranker.py:9-85`<br>`finance-rag/orchestration/query_orchestrator.py:171-177` | Yes (`ms-marco-MiniLM-L-6-v2`) | `evaluation/v1/run_benchmark_final20.py` |
| **Parent-Child / Superchunk Expansion** | IMPLEMENTED_AND_WIRED | `finance-rag/orchestration/context_expansion.py:14-190`<br>`finance-rag/orchestration/query_orchestrator.py:202-208` | Optional parameter (defaults to `mode="none"`, supports `"parent"`, `"superchunk"`) | `scratch/test_context_expansion.py` |
| **Structured Financial Facts Repository** | NOT_PRESENT (Active DB) / STUB (Code) | `finance-rag/storage/schema.sql:23-38`<br>`finance-rag/storage/postgres.py:145-180` | No (`financial_facts` table does not exist in active Supabase DB) | NONE (DB execution errors on table query) |
| **Deterministic Python Calculator** | IMPLEMENTED_AND_WIRED | `finance-rag/orchestration/calculator.py:11-160`<br>`finance-rag/orchestration/query_orchestrator.py:214-220, 594-597` | Yes for queries analyzed as `NUMERICAL` | `scratch/test_calculator.py` |
| **Answer Validator (Claims, Figures, Citations)** | IMPLEMENTED_AND_WIRED | `finance-rag/orchestration/validator.py:15-420`<br>`finance-rag/orchestration/query_orchestrator.py:280-305` | Yes | `scratch/test_validator.py` |
| **Bounded Retry / Self-Correction** | IMPLEMENTED_AND_WIRED | `finance-rag/orchestration/targeted_retry.py:12-260`<br>`finance-rag/orchestration/self_correction.py:10-140`<br>`finance-rag/orchestration/query_orchestrator.py:307-350` | Yes (max 2 retries on validation failure) | `scratch/test_targeted_retry.py`<br>`scratch/test_self_correction.py` |
| **Abstention Mechanism** | IMPLEMENTED_AND_WIRED | `finance-rag/orchestration/abstention.py:12-135`<br>`finance-rag/orchestration/query_orchestrator.py:228-245, 560-577` | Yes (triggers when retrieved candidates == 0 or confidence insufficient) | `scratch/test_abstention.py` |
| **Semantic Cache** | IMPLEMENTED_AND_WIRED | `finance-rag/orchestration/semantic_cache.py:12-165`<br>`finance-rag/orchestration/query_orchestrator.py:108-118, 488-522` | Yes (stores in `semantic_cache` table) | `scratch/test_semantic_cache.py` |
| **Multimodal Ingestion (Tables/Charts/Figures)** | PARTIAL (Tables via Docling Markdown) / STUB (VLM Vision) | `finance-rag/ingestion/parser.py:52-56`<br>`finance-rag/multimodal/vlm_gateway.py:13-97` | Tables: Yes via Docling.<br>VLM Vision: No (raises `VLMUnavailableError` unless `use_mock=True`) | `scratch/test_docling_formats.py`<br>`evaluation/v1/setup_visual_mocks.py` |

---

## 3. Discrepancies Between Paper Claims and Repository Implementation

1. **Orchestration Framework Claim**:
   - *Paper Claim (Section III-A, III-F, IV)*: "LangGraph orchestrates the full query workflow including memory loading, query analysis and rewriting, routing, graph and hybrid retrieval, ranking, context building, reasoning, computation, answering, validation, and targeted retries."
   - *Code Evidence*: LangGraph is used **only** in the V0 prototype (`finance-rag/rag.py:9-112`) for `START -> retrieve -> rerank -> generate -> END`. The V1 pipeline is orchestrated by a custom Python class `QueryOrchestrator` in `finance-rag/orchestration/query_orchestrator.py:62-425`. `langgraph` is neither imported nor invoked in V1.

2. **Neo4j Relationship Graph Claim**:
   - *Paper Claim (Section III-A, III-C, IV-B)*: "Neo4j for the relationship/navigation graph... stores relationships between financial entities and evidence."
   - *Code Evidence*: `finance-rag/graph/neo4j_client.py` and `finance-rag/graph/graph_retriever.py` are implemented, but no active Neo4j database instance is provisioned in the runtime environment (`client.is_available() == False`). Queries safely fallback to returning an empty candidate list (`[]`).

3. **Structured Financial Facts Database Claim**:
   - *Paper Claim (Section III-C, III-E)*: "Structured financial facts represent numerical financial information with attributes such as company, metric, period, value, unit, comparison period... PostgreSQL is the system of record for... financial facts."
   - *Code Evidence*: Schema definition exists in `finance-rag/storage/schema.sql:23-38`, but the table `financial_facts` was not migrated to the active PostgreSQL database (`psycopg.errors.UndefinedTable: relation "financial_facts" does not exist`). Numerical processing in V1 uses LLM plan extraction followed by deterministic Python evaluation in `finance-rag/orchestration/calculator.py`.

4. **Vision/Chart VLM Multimodal Claim**:
   - *Paper Claim (Section III-B, III-E, IV-A)*: "LLM/VLM Reasoning layer: It handles the normal text and visual queries... Text, tables, charts and figures are converted into structured evidence objects."
   - *Code Evidence*: Tables are parsed into Markdown text by IBM Docling in `finance-rag/ingestion/parser.py:52-56`. However, visual chart/figure interpretation in `finance-rag/multimodal/vlm_gateway.py:39` raises `VLMUnavailableError("No active VLM provider available. Use mock mode for evaluation.")` because production VLM endpoints are unconfigured, requiring mock fixtures.
