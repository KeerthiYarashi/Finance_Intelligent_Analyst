# V1 Backend Integration Audit

## Overview
This document serves as the file ownership map and migration plan for the Phase 23 integration of the Finance Intelligent Analyst V1 backend application.

## 1. File Ownership Map

### V0-Owned Files (Legacy Baseline)
These files represent the original V0 baseline RAG implementation. They must be preserved and remain functionally isolated.
- `finance-rag/app.py`: V0 Streamlit frontend.
- `finance-rag/api/main.py`: V0 FastAPI backend.
- `finance-rag/rag.py`: V0 Retrieval and Generation logic (ChromaDB + Ollama).
- `finance-rag/ingest.py`: V0 PDF ingestion and indexing logic (PyPDFLoader + FastEmbed).
- `notebooks/00_v0_baseline_rag.ipynb`: V0 research notebook.

### V1-Owned Files (Research Modules)
These files represent the current V1 research pipeline spanning Phases 4–22. They will be integrated via a service layer without duplicating their logic.
- `finance-rag/ingestion/`: Document parsing and chunking.
- `finance-rag/embeddings/`: Text and visual embeddings.
- `finance-rag/storage/`: PostgreSQL/pgvector storage implementation.
- `finance-rag/retrieval/`: Hybrid retrieval, cross-encoder, MMR.
- `finance-rag/orchestration/`: Query orchestration, calculation, validation, self-correction, memory mechanisms.
- `finance-rag/multimodal/`: Visual evidence processing.
- `finance-rag/graph/`: Neo4j integration (evaluated in Phase 20).
- `evaluation/v1/`: Evaluation scripts and datasets.

### Shared Infrastructure
- `.env`: Environment variables and secrets.
- `requirements.txt`: Python dependencies.
- `data/`: Raw financial documents.

## 2. Action Plan

| Existing component | Current purpose | V0/V1 | Planned action |
| --- | --- | --- | --- |
| `finance-rag/app.py` | V0 Streamlit application | V0 | Preserve as legacy. Do not connect to V1. |
| `finance-rag/api/main.py` | V0 API routes | V0 | Preserve as legacy. Do not reuse for V1. |
| `finance-rag/rag.py` | V0 pipeline logic | V0 | Preserve unchanged. |
| `finance-rag/ingest.py` | V0 document ingestion | V0 | Preserve unchanged. |
| `finance-rag/orchestration/query_orchestrator.py` | V1 core engine | V1 | Integrate through new V1 service adapter layer. |
| `finance-rag/storage/postgres.py` | V1 database client | V1 | Reuse via the V1 orchestrator and service layer. |
| `evaluation/` & `results/` | Research outcomes | Both | Preserve entirely. |

## 3. Planned Target Tree

The new V1 backend will be built in a dedicated `finance-rag/v1/` directory to prevent any overlap or accidental corruption of V0 files, which currently reside in the `finance-rag/` root and `finance-rag/api/`.

```
finance-rag/
├── app.py (V0 frontend)
├── api/ (V0 backend)
├── rag.py (V0 RAG logic)
├── ingest.py (V0 ingest logic)
├── v1/
│   ├── api/
│   │   ├── main.py
│   │   ├── dependencies.py
│   │   ├── error_handlers.py
│   │   └── routes/
│   │       ├── health.py
│   │       ├── workspaces.py
│   │       ├── companies.py
│   │       ├── documents.py
│   │       ├── conversations.py
│   │       ├── chat.py
│   │       └── sources.py
│   ├── schemas/
│   │   ├── common.py
│   │   ├── document.py
│   │   ├── conversation.py
│   │   └── chat.py
│   ├── services/
│   │   └── finance_service.py
│   ├── config.py
│   └── README.md
├── ingestion/ (V1 implementation)
├── storage/ (V1 implementation)
└── ...
```

## 4. Migration Risks & Rollback Approach
- **Import Conflicts**: V0 and V1 could clash if dependencies are updated. By keeping V1 routes in a completely separate package (`finance-rag/v1/api`), we avoid stepping on `finance-rag/api/main.py`.
- **Database Pollution**: V1 routes must strictly respect workspace and company isolation to avoid mingling documents during testing.
- **Rollback**: If the V1 API integration fails, it can be easily removed by deleting `finance-rag/v1/` without affecting the rest of the research pipeline.
