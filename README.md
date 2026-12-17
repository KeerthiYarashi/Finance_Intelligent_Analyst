# Finance Intelligent Analyst

An evidence-grounded financial document analysis and Retrieval-Augmented Generation (RAG) platform built with **FastAPI**, **LangGraph**, **Next.js**, **Docling**, and **PostgreSQL (`pgvector`)**.

The system ingests quarterly earnings releases, annual reports, slide decks, and financial tables, then answers complex analytical and comparative questions with deterministic numerical verification, source-page citations, multi-turn memory, and strict anti-hallucination abstention.

---

## Key Capabilities

* **Multi-Format Document Ingestion (`Docling`):** Parses `PDF`, `DOCX`, `PPTX`, and image files (`PNG`, `JPG`, `JPEG`, `WEBP`), preserving table structures, bounding boxes, and page numbers (`finance-rag/ingestion/`).
* **Hybrid Retrieval & Reranking:** Combines dense vector search (`FastEmbed` `BAAI/bge-small-en-v1.5` stored in Supabase PostgreSQL) with BM25 lexical retrieval, Reciprocal Rank Fusion (RRF), and `CrossEncoder` reranking (`cross-encoder/ms-marco-MiniLM-L-6-v2`), plus optional Neo4j relationship lookup.
* **LangGraph Orchestration (`V1`):** Unified workflow for both standard and SSE streaming chat (`finance-rag/orchestration/workflow.py` — see [docs/langgraph_workflow.md](docs/langgraph_workflow.md)).
* **Deterministic Calculation & Verification:**
  * Python financial calculator for growth rates, margins, ratios, and differences (`calculator.py`).
  * Explicit statement reader for three-month income statement tables (`statement_reader.py`).
  * `EvidenceValidator` checks citations, fiscal period alignment, fact bindings, and derived quantities, with bounded self-correction, targeted retry, and fail-closed abstention (`validator.py`, `abstention.py`).
* **Short-Term, Long-Term & Semantic Caching:**
  * **Short-Term Memory:** PostgreSQL-backed conversation turns and follow-up resolution (`conversation_memory.py`).
  * **Long-Term Memory:** Tenant-scoped `PostgresStore` document catalog and verified company facts (`long_term_store.py`, `company_memory.py`).
  * **Semantic Answer Cache:** Evidence-aware response caching with source-hash invalidation (`semantic_cache.py`).
* **Modern Web Interface:** Decoupled **Next.js 16 / React 19 / Tailwind CSS** frontend (`frontend/`) with workspace/company scoping, document upload & status tracking, streaming responses, and inline source citations.

---

## Architecture Overview

```mermaid
flowchart TD
    UI["Next.js Frontend (localhost:3000)"] --> API["FastAPI Backend (127.0.0.1:8000/api/v1)"]
    API --> Docs["Document Service: Docling -> Chunker -> FastEmbed -> Supabase"]
    API --> Graph["LangGraph Workflow"]
    Graph --> Mem["Short-Term & Long-Term Memory (PostgreSQL)"]
    Graph --> Cache["Semantic Answer Cache"]
    Graph --> Ret["Hybrid Retrieval (pgvector + BM25 + RRF + CrossEncoder + Neo4j)"]
    Ret --> Calc["Deterministic Calculator & Statement Reader"]
    Calc --> LLM["LLM Gateway (Groq / Ollama)"]
    LLM --> Val["EvidenceValidator -> Bounded Recovery / Abstention"]
```

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | Next.js 16, React 19, TypeScript, Tailwind CSS v4, Lucide Icons |
| **Backend API** | FastAPI, Uvicorn, Pydantic |
| **Orchestration** | LangGraph, LangChain |
| **Document Parsing & Embeddings** | Docling, FastEmbed (`BAAI/bge-small-en-v1.5`), Sentence-Transformers (`ms-marco-MiniLM-L-6-v2`) |
| **Storage & Graph** | Supabase PostgreSQL (`pgvector`), Neo4j (optional) |
| **LLM Providers** | Groq (`qwen/qwen3.8-27b` default), Ollama (local), optional CAG mode |

---

## Quick Start

### 1. Prerequisites
* **Python 3.10+** (with project `venv` configured)
* **Node.js 20+** and `npm`
* **Supabase PostgreSQL** database (`SUPABASE_DB_URL`)
* **Groq API Key** (`GROQ_API_KEY`) or local **Ollama**

### 2. Environment Configuration
Create a `.env` file in the repository root:

```env
SUPABASE_DB_URL=postgresql://postgres.<project_ref>:<password>@<host>:5432/postgres
GROQ_API_KEY=your_groq_api_key

# Optional: Neo4j graph retrieval
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=your_password

# Optional: LLM overrides
# LLM_PROVIDER=groq
# LLM_MODEL=qwen/qwen3.8-27b
```

### 3. Install Dependencies

**Backend:**
```powershell
.\venv\Scripts\activate
pip install -r finance-rag\requirements.txt
```

**Frontend:**
```powershell
cd frontend
npm install
```

### 4. Run the Application

#### Option A: One-Click Launcher (Windows)
From the repository root:
```powershell
.\run_all.bat
```
This launches both the FastAPI backend (`http://127.0.0.1:8000/docs`) and the Next.js frontend (`http://localhost:3000`).

#### Option B: Run Services Manually

**Terminal 1 — FastAPI Backend:**
```powershell
.\venv\Scripts\python.exe -m uvicorn v1.api.main:app --app-dir finance-rag --reload --host 127.0.0.1 --port 8000
```
*(Or run `.\run_backend_cag.bat` to start with `CAG_MODE=auto` and `LLM_PROVIDER=groq`.)*

**Terminal 2 — Next.js Frontend:**
```powershell
cd frontend
npm run dev
```

---

## API Endpoints (`/api/v1`)

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/health` | Liveness check |
| `GET` | `/api/v1/health/ready` | Readiness check (database & dependencies) |
| `POST` | `/api/v1/documents/upload` | Upload & index a document (`workspace_id`, `company_id`, `file`) |
| `GET` | `/api/v1/documents` | List indexed documents for a workspace/company |
| `POST` | `/api/v1/chat` | Synchronous Q&A through the LangGraph workflow |
| `POST` | `/api/v1/chat/stream` | Server-Sent Events (SSE) streaming Q&A |

Interactive Swagger documentation is available at `http://127.0.0.1:8000/docs`.

---

## Testing & Evaluation

### Unit & Component Tests
```powershell
$env:PYTHONPATH="finance-rag"
python -m unittest scratch.test_validator scratch.test_abstention scratch.test_statement_reader
```

### Token & Cache Optimization Benchmarks
Test semantic-cache policy and prompt-cache receipts (offline):
```powershell
$env:PYTHONPATH="finance-rag"
python -m unittest scratch.test_cache_cost_comparison scratch.test_prompt_cache_receipts
```
Run live cold-vs-repeat cache cost comparison:
```powershell
$env:PYTHONPATH="finance-rag"
python -m scratch.run_cache_cost_comparison
```

### Research Evaluation Dashboard
Serve the local research workspace and evaluation dashboard at `http://127.0.0.1:8877`:
```powershell
$env:PYTHONPATH="scratch;finance-rag"
python scratch\serve_research_review.py --study eval_artifacts\research_studies\20261018T225157518299Z
```

---

## Project Structure

```text
Finance-Intelligent-Analyst/
├── finance-rag/
│   ├── v1/
│   │   ├── api/                # FastAPI app & routes (health, documents, chat)
│   │   ├── services/           # DocumentService & ChatService
│   │   ├── adapters/           # Storage & orchestrator adapters
│   │   └── schemas/            # Pydantic request/response models
│   ├── ingestion/              # FileRouter & Docling FinancialDocumentParser
│   ├── retrieval/              # Chunker, BM25, hybrid retriever, RRF, CrossEncoder
│   ├── embeddings/             # FastEmbed wrapper (BAAI/bge-small-en-v1.5)
│   ├── orchestration/          # LangGraph workflow, memory, cache, validator, LLM gateway
│   ├── verification/           # Statement reader, operand binding, calculation verification
│   ├── graph/                  # Neo4j client, graph builder & retriever
│   └── storage/                # Supabase PostgreSQL persistence
├── frontend/                   # Next.js 16 + React 19 web application
├── evaluation/                 # Benchmark runners & research dashboard HTML
├── eval_artifacts/             # Recorded benchmark metrics, traces & cost reports
├── docs/                       # Workflow & architecture documentation
├── run_all.bat                 # Windows combined launcher
├── run_backend.bat             # Windows backend launcher
├── run_backend_cag.bat         # Windows backend launcher (CAG mode)
└── run_frontend.bat            # Windows frontend launcher
```

---

## Links

* **Repository:** [KeerthiYarashi/Finance-Intelligent-Analyst](https://github.com/KeerthiYarashi/Finance-Intelligent-Analyst)
* **Demo Video:** [YouTube Walkthrough](https://youtu.be/aGl8DzhlGwA?feature=shared)
* **Workflow Documentation:** [docs/langgraph_workflow.md](docs/langgraph_workflow.md)
