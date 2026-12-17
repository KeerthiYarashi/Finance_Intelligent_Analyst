# Finance Intelligent Analyst — Next.js Frontend

Production frontend for **Finance Intelligent Analyst**, an autonomous evidence-grounded financial intelligence and filings analysis platform.

Built with Next.js (App Router), TypeScript (strict), Tailwind CSS (Type warm editorial theme), and Lucide React.

---

## 1. Quickstart & Run Commands

### Prerequisites
- Node.js 18+ (Node 20+ recommended)
- Python 3.10+ with active FastAPI backend

### Environment Configuration
Copy `.env.example` to `.env.local` if custom configuration is needed:
```env
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
NEXT_PUBLIC_CHAT_TIMEOUT_MS=120000
NEXT_PUBLIC_UPLOAD_TIMEOUT_MS=300000
NEXT_PUBLIC_DEMO_WORKSPACE_ID=workspace_default
NEXT_PUBLIC_DEMO_COMPANY_ID=msft
```

### Install & Run
```bash
# Install dependencies
npm install

# Run development server
npm run dev

# Production build and typecheck
npm run build
npm run start
```
The application will be accessible at `http://localhost:3000`.

---

## 2. FastAPI CORS Configuration

The FastAPI backend (`v1/api/main.py`) must configure CORS to allow requests from the Next.js origin:

```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)
```

---

## 3. Verified Endpoint Contract Table

Verified against running FastAPI `/openapi.json` and active endpoints:

| Route | Method | Request Schema | Response Schema | Status |
| :--- | :--- | :--- | :--- | :--- |
| `/api/v1/health` | `GET` | *None* | `{ status: "ok", version: "v1.0.0" }` | **LIVE** |
| `/api/v1/health/ready` | `GET` | *None* | `{ status: "ready", database: "connected" }` | **LIVE** |
| `/api/v1/chat` | `POST` | `ChatRequest`: `{ workspace_id, company_id, message, conversation_id? }` | `ChatResponse`: `{ answer, conversation_id, validation_status, abstained, sources, calculations, latency_ms }` | **LIVE** |
| `/api/v1/chat/stream` | `POST` | `ChatRequest` (same) | `text/event-stream` (SSE): `metadata` → `token` → `done` | **LIVE** |
| `/api/v1/documents/upload` | `POST` | `multipart/form-data`: `workspace_id`, `company_id`, `file` (.pdf, .docx, .pptx, .jpg, .jpeg, .png, .webp) | `DocumentUploadResponse`: `{ document_id, status, filename, evidence_count, chunks_count, is_duplicate, message }` | **LIVE** |
| `/api/v1/documents` | `GET` | Query params: `workspace_id?`, `company_id?` | `List[dict]` | **LIVE** |

---

## 4. Feature Availability Matrix

| Feature | Classification | Description & Behavior |
| :--- | :--- | :--- |
| **Health & Readiness** | **LIVE** | Checked via `/health` and `/health/ready`; popover with manual refresh button. |
| **Streaming Chat** | **LIVE** | Native SSE (`POST /api/v1/chat/stream`) with inline blinking cursor (`▋`). |
| **Non-streaming Chat** | **LIVE** | Fallback synchronous request when streaming encounters immediate network error. |
| **Evidence Citations** | **LIVE** | Grounded sources displayed with filename, page, section, and excerpt in Evidence Drawer. |
| **Deterministic Calculations** | **LIVE** | Visualized in CalculationCard with inputs, steps, and bold computed result. |
| **Abstention Refusal** | **LIVE** | Verbatim `abstention_reason` rendered in amber AbstentionCard when evidence is insufficient. |
| **Document Upload** | **LIVE** | Drag-and-drop ingestion with duplicate file detection alert banner. |
| **Workspace Scope** | **SESSION** | Stored in `sessionStorage`; selects data scope, not user authentication. |
| **Chat & Upload History** | **SESSION** | Kept in-memory and tab storage only; reset on "New Chat" or "Clear Session". |
| **Calculation Ledger** | **SESSION** | Tabulated from chat responses received in current browser tab. |
| **User Sign-in / SSO** | **DISABLED** | Visible with tooltip: *"Requires backend authentication (not available yet)"*. |
| **Persistent History** | **DISABLED** | Visible with tooltip: *"Requires server-side session persistence"*. |
| **Direct PDF Jump Viewer** | **DISABLED** | Visible with tooltip: *"No document viewer endpoint available"*. |
| **Answer Feedback** | **DISABLED** | Report button visible with tooltip: *"Feedback endpoint coming later"*. |

---

## 5. Security & Content Security Policy (CSP)

### Recommended CSP Header
```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self' http://localhost:8000 http://127.0.0.1:8000; font-src 'self' data:; object-src 'none'; frame-ancestors 'none';
```

### Safety Principles Implemented
- **No `dangerouslySetInnerHTML`**: All backend text is parsed into safe React text tokens.
- **Untrusted Backend Input**: HTML tags in responses are safely escaped.
- **Data Scope Isolation**: Workspace and Company IDs are treated purely as data partition filters, never presented as passwords or user security.
- **No Document Storage in `localStorage`**: Avoids client-side leaks of sensitive financial filings.
