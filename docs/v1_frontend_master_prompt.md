# MASTER PROMPT — Finance Intelligent Analyst V1 Frontend

## 1. Role and objective

Act as a senior frontend engineer, UI/UX designer, and API integration engineer.

Build a polished, responsive frontend for my existing AI research project:

**Finance Intelligent Analyst: An Evidence-Grounded Multimodal Hybrid RAG Framework for Financial Document Analysis**

**Core product slogan:**

> “Graph navigates. Hybrid RAG retrieves. Structured data calculates. Evidence validates. LLM explains.”

Build a real frontend that integrates with my existing V1 FastAPI backend. Do not create a static mockup or a fake chatbot.

### Required frontend technologies

* Next.js with the App Router
* TypeScript
* Tailwind CSS
* Lucide React icons
* Fetch API for backend communication
* Use reusable components, a clean component hierarchy, and maintainable TypeScript types.
* **Do not use the Pages Router unless absolutely necessary.**
* Do not rebuild or replace the FastAPI backend.

The existing project contains V0 and V1 implementations. **This frontend is for V1 only.** Do not modify, replace, or break V0.

---

## 2. Design reference

Use the uploaded Cortex AI chatbot screenshot and the Dribbble reference as visual inspiration:
[https://dribbble.com/shots/26679459-AI-ChatBot-UX-UI-Design](https://dribbble.com/shots/26679459-AI-ChatBot-UX-UI-Design)

Do not copy the reference pixel-for-pixel. Create an original finance-oriented interface inspired by its visual language.

### Visual direction

Build a clean, premium AI workspace with:
* A minimal left sidebar
* A spacious main chat workspace
* Soft lavender and violet accents
* White or very light neutral backgrounds
* Subtle borders, shadows, and rounded corners
* Generous spacing and clear typography
* Small, purposeful animations
* Responsive behavior for desktop, tablet, and mobile
* A refined financial-research aesthetic rather than a generic chatbot template

Suggested palette:
* Primary background: `#F8F8FC`
* Main surface: `#FFFFFF`
* Primary accent: `#8B6AE8`
* Soft accent: `#F0EAFE`
* Main text: `#191923`
* Secondary text: `#777789`
* Borders: `#E9E7F1`
* Success, warning, and error colors must remain distinguishable and accessible

Use CSS variables so the theme can be changed easily.
Avoid excessive gradients, glassmorphism, giant cards, distracting animations, and unnecessary decorative elements.

### Layout inspired by Cortex

**Left sidebar (Navigation)**
Build a professional SaaS-like sidebar with exactly these 5 items:
* Overview (Home dashboard)
* Ask Finance AI (The main chat interface)
* Documents (Upload and view session documents)
* Calculations (A view for inspecting calculated results returned from chat)
* Settings (Configure `workspace_id`, `company_id`, and API URL)

*A compact backend connection indicator should also be present in the sidebar.*
*(Note: There is NO persistent conversation history API in V1, so do not add a real history list).*

**Main workspace - Overview**
This is a task-focused home screen, not an analytics-heavy dashboard.
* Include a primary call to action: "Ask Finance AI".
* Include an "Upload a report" action.
* Show recent upload results from the current session only.
* Show system availability (Backend health and readiness).
* **CRITICAL:** Avoid placeholder cards such as “Revenue ₹50M,” “1,240 documents,” or “99.8% accuracy.” These require actual data and would misrepresent the system.

**Main workspace - Ask Finance AI (New Conversation)**
* A restrained visual identity or small abstract finance/AI illustration
* Heading: “What would you like to understand about your financial documents?”
* Supporting text explaining that answers are grounded in available financial documents
* A large prompt composer
* Suggested finance-research tasks: "Summarize a report", "Compare periods", "Verify a figure", "Calculate a change".
* A clear research-mode or evidence-grounding indicator

For an active conversation:
* User and assistant messages
* Citation references
* Expandable evidence details
* Structured calculation results when returned
* Validation status and abstention explanations
* Copy-answer action
* New conversation action
*(Note: Streaming is not implemented in V1, answers arrive synchronously in one JSON payload).*

The layout should feel like a real research product, not a landing page with a chatbot pasted into it.

---

## 3. Mandatory first step: inspect the existing repository

Before implementing anything, inspect:
1. `docs/v1_backend_phase23_1_audit.md`
2. `docs/v1_backend_phase23_2_ingestion_report.md`
3. The actual Pydantic request and response schemas in `finance-rag/v1/schemas/chat.py` and `finance-rag/v1/schemas/document.py`.
4. The FastAPI route definitions in `finance-rag/v1/api/routes/`.

**The actual running backend and its schemas are the source of truth.** Documentation is supporting information, not proof that an endpoint exists.

Before coding, write a brief implementation plan and an endpoint contract table. Then proceed with the frontend implementation without waiting for additional approval unless an essential blocker prevents progress.

---

## 4. Backend integration contract

The **verified V1 endpoints** from the current implementation report are:

| Method | Endpoint                   | Request Format       | Purpose                    |
| ------ | -------------------------- | -------------------- | -------------------------- |
| GET    | `/api/v1/health`           | `None`               | Basic backend health       |
| GET    | `/api/v1/health/ready`     | `None`               | Dependency/readiness check |
| POST   | `/api/v1/chat`             | `application/json`   | Submit a research question |
| POST   | `/api/v1/documents/upload` | `multipart/form-data`| Synchronous document upload|

**STRICT RULE:** Do not assume that any other endpoint exists. Do NOT invent endpoints for:
* Listing documents
* Retrieving document status (uploads are synchronous)
* Listing past conversations or loading historical messages
* Deleting documents
* User authentication or workspace management
* Streaming chat responses

### Centralized API client

Create a small typed API client module, for example: `lib/api.ts` or `src/lib/api.ts`.
It must:
* Read the backend URL from an environment variable: `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000` (or dynamic environment configuration).
* Use `fetch()` with correct request headers and body formats.
* Handle JSON and non-JSON responses safely.
* Handle HTTP errors and network failures.
* Support multipart file uploads without manually setting the multipart boundary.
* Apply sensible request timeouts or cancellation where appropriate.
* Never silently substitute fabricated responses when an API request fails.

Use `NEXT_PUBLIC_API_BASE_URL` as the base URL. If the browser calls FastAPI directly, FastAPI CORS is already configured to allow all origins.

### Next.js architecture and security

* Use **Server Components** for static layout and non-interactive content where appropriate.
* Use **Client Components** for the interactive chat, file upload, citations, calculations, and workspace settings.
* Keep interactive chat state in the browser; do not claim persistent server-side conversation history.
* Use a centralized typed API client and shared TypeScript interfaces matching the actual FastAPI schemas.
* Keep backend configuration in environment variables.
* **Do not expose backend secrets or provider API keys** through `NEXT_PUBLIC_*` variables.
* **Do not add a Next.js API proxy or route handlers** unless they solve a clearly identified requirement. If a proxy is necessary, implement it deliberately and document how it handles errors, uploads, and security.
* Do not treat workspace/company IDs supplied by the client as authentication or authorization.

### API request and response schemas

Inspect the real Pydantic models in the repository. The fields listed below are provisional until you check the actual Pydantic models. In particular, calculation and citation structures must match the real response types.

**Chat Request (`application/json`)**:
* `workspace_id` (string)
* `company_id` (string)
* `conversation_id` (string, optional)
* `message` (string)

**Chat Response**:
* `answer` (string)
* `conversation_id` (string)
* `status` (string)
* `abstained` (boolean)
* `abstention_reason` (string, optional)
* `validation_status` (string, optional)
* `sources` (Array of objects containing `evidence_id`, `document_id`, `source_filename`, `page`, `excerpt`, etc.)
* `calculations` (Object, optional)
* `latency_ms` (number, optional)

**Document Upload Request (`multipart/form-data`)**:
* `workspace_id` (string field)
* `company_id` (string field)
* `file` (file object)

**Document Upload Response**:
* `document_id` (string)
* `workspace_id` (string)
* `company_id` (string)
* `status` (string, returns "COMPLETED")
* `filename` (string)
* `evidence_count` (integer, number of chunks extracted)
* `chunks_count` (integer, number of vectors indexed)

---

## 5. Feature A — Research chat

This is the primary feature. Create a research chat interface where a user can ask questions about indexed financial documents.

### Chat behavior
1. User enters a question.
2. Frontend validates that the input is not empty.
3. Show a loading indicator while the synchronous request is pending. These requests may take 10–30 seconds or longer. Use a generous configurable timeout and an abort mechanism.
4. Clearly distinguish request cancellation or a network timeout from a backend-generated answer.
5. Prevent accidental duplicate submissions while a request is in progress.
6. Display the returned answer.
7. Render returned citations, calculations, validation status, and abstention state when available.
8. Preserve the returned `conversation_id` and send it with subsequent messages in the same session.
9. Keep messages in the current browser session DOM (no server-side persistence).
10. Show a retry action after recoverable failures.

### Research-mode transparency
Where appropriate, display a compact label such as: “Evidence-grounded research”. Do not claim that the frontend itself performs retrieval or validation.

---

## 6. Feature B — Evidence and citations

When the backend returns `sources` in the `ChatResponse`, show a compact evidence section beneath or beside the answer.

Each evidence item should display the fields actually available, for example:
* Source document name (`source_filename`)
* Page number (`page`)
* Relevant excerpt (`excerpt`)

### Citation interactions
* Each citation must be a real button that expands its evidence in a panel. Do NOT try to link to a document URL unless a specific document download endpoint is later provided (there is none currently).
* If a source field is absent, omit it cleanly.
* If there are no citations (e.g. `sources` is empty), do not render the citation panel. Do not create fake citations.

---

## 7. Feature C — Structured calculations

If the `calculations` object is returned in the chat response, present it clearly in a compact calculation card.

Rules:
* The Calculations Page (`/calculations`) should show calculation results returned during the current browser session.
* Include an empty state when no calculations have been returned yet. Do not invent a calculations-list API.
* Use actual returned calculation values.
* Do not recalculate the result in JavaScript.
* Do not invent currency symbols or inputs.
* Clearly distinguish a returned calculation from the LLM-generated text answer.

---

## 8. Feature D — Validation and abstention

The backend can validate evidence and may abstain when it cannot support a reliable answer. This is a first-class feature.

### Validation display
If `validation_status` is returned (e.g. `PASS`, `FAIL`, `UNCERTAIN`, `NOT_APPLICABLE`), display appropriate labels and distinct visual treatments.

### Abstention display
If `abstained` is `true`:
* Show a clear “Insufficient evidence” or equivalent state.
* Display the `abstention_reason` or `answer` as the explanation.
* Do not style it as a successful answer.
* Do not hide it or replace it.

---

## 9. Feature E — Document upload

Create a dedicated Documents screen or modal/drawer that allows the user to select financial documents and upload them to the backend.

### Upload interface
* Drag-and-drop area and File picker
* File name and size
* Processing state while the request is pending (Uploads are synchronous and may take 10-20 seconds to parse and embed).
* Success, partial-success, and error states. If a request fails, show the error and **avoid automatically retrying the upload**. A retry might result in duplicate chunks or documents.
* Display the returned `evidence_count` and `chunks_count` on success.

**CRITICAL INGESTION RULE**: 
The Phase 23.2 update made the upload endpoint completely synchronous. It parses, chunks, embeds, and indexes the document before returning HTTP 200. Do not simulate background processing or fake a progress bar. Wait for the `fetch` to complete. Do not invent a document library backed by fake records; a session-only list of files uploaded in the current browser tab is acceptable.

---

## 10. Feature F — Workspace and company scope

The backend expects `workspace_id` and `company_id` strings for every request.
* Provide a small, understandable setup panel or configuration modal for the user to set their current `workspace_id` and `company_id`.
* Store these in `localStorage` or session memory to send with every API call.
* Do not invent a workspace-management API. Do not imply that the user has authenticated successfully when no authentication exists.
* **Important:** These IDs are just scope values, not security credentials. Keep the UI suitable for a controlled demo until proper authentication and server-side authorization exist.

---

## 11. Feature G — Conversation experience

Provide a polished chat experience with:
* New chat (resets the local `conversation_id` and clears DOM).
* Clear distinction between user and assistant messages.
* Loading indicator.
* Scroll management that does not jump unexpectedly.
* Keyboard support (Enter to send, Shift+Enter for newline).

---

## 12. Feature H — Backend health

Use the verified health endpoints (`/api/v1/health` and `/api/v1/health/ready`) to show whether the backend is reachable.
Handle a backend that is offline without crashing the application. Do not poll excessively (e.g., once on load is fine).

---

## 13. Final execution rules

* Inspect first, implement second.
* Preserve V0.
* Use the real V1 backend schemas.
* Do not invent APIs, fake progress, or fake conversation history.
* **Do not use the Pages Router unless required. Use Next.js App Router, TypeScript, and Tailwind CSS.**
* Run tests and report actual results.

At completion, report the files created, how to run the frontend, verified endpoints, and any limitations encountered.

## 13. Suggested project structure

Adapt this structure to the Next.js App Router layout:

``
src/
* app/
  * layout.tsx (Sidebar and global layout)
  * page.tsx (Overview / Home dashboard)
  * ask/page.tsx (Ask Finance AI chat)
  * documents/page.tsx (Upload and session documents)
  * calculations/page.tsx (View returned calculations)
  * settings/page.tsx (Configure workspace/company)
* components/
  * Sidebar.tsx
  * Dashboard/
    * HealthStatus.tsx
  * Chat/
    * ChatWindow.tsx
    * Message.tsx
    * Citation.tsx
    * CalculationCard.tsx
  * Documents/
    * UploadModal.tsx
* lib/
  * api.ts
  * types.ts
  * utils.ts
``
Avoid one enormous React component. Keep modules small, typed, and focused.
