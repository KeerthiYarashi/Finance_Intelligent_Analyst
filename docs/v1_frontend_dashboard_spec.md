# V1 Frontend Dashboard Specification

## Overview
This document serves as the handoff specification for the frontend AI to build the V1 Finance Intelligent Analyst application. The frontend must consume the new `finance-rag/v1/api` backend while ensuring premium aesthetics and strict logical separation of workspaces.

## 1. Aesthetics & Technology Stack
The frontend must be built as a modern, premium web application with the following stack:

*   **Framework:** Next.js (or React baseline) for robust routing and component management.
*   **Styling:** TailwindCSS for rapid UI component styling. The design must incorporate modern elements like glassmorphism, subtle gradients, and dark mode optimizations.
*   **Data Visualization:** Recharts or Chart.js to render any numerical or financial calculation results returned by the backend (e.g., when `calculations` object is populated).
*   **Animations:** Framer Motion for micro-interactions, specifically smooth transitions for chat messages, loading skeletons, and hover effects on source citations.

## 2. Layout Structure
The application should use a three-pane responsive layout:

*   **Left Sidebar (Navigation & State):**
    *   Workspace and Company switcher (dropdowns or lists).
    *   Document upload zone with drag-and-drop capability.
    *   Real-time upload and processing status indicators (progress bars).
*   **Main View (Chat Interface):**
    *   The primary interaction zone.
    *   Clean chat bubbles distinguishing user queries from the AI's responses.
    *   Clear indication of "Abstention" states (when the AI refuses to answer due to lack of evidence).
    *   Inline citation markers (e.g., `[1]`, `[2]`) that correspond to the sources array.
*   **Right Sidebar (Context & Evidence):**
    *   Collapsible pane that opens when a user clicks a citation marker.
    *   Displays the full deep-dive evidence, including source filename, page number, section, and the raw text excerpt.
    *   Displays calculation breakdowns if the response includes quantitative analysis.

## 3. Backend API Contract
The frontend will communicate strictly with the `/api/v1` prefix. It must **never** connect directly to PostgreSQL or Neo4j.

### Base URL
`http://localhost:8000/api/v1`

### Endpoints

**1. Health / Readiness**
*   `GET /health/ready`
*   Used to ensure the API and Database are alive before allowing interactions.

**2. Chat Submission**
*   `POST /chat`
*   **Payload:**
    ```json
    {
      "workspace_id": "string",
      "company_id": "string",
      "conversation_id": "string (optional)",
      "message": "string"
    }
    ```
*   **Response:** Expects `answer`, `status`, `abstained`, `sources` (array of evidence objects), and `calculations`.

**3. Document Upload**
*   `POST /documents/upload`
*   **Payload:** `multipart/form-data` containing `workspace_id`, `company_id`, and `file`.
*   **Response:** `document_id`, `status`.

## 4. UI/UX Requirements
1.  **Strict Isolation:** The UI must never allow a user to chat without selecting a Workspace and Company first.
2.  **Evidence Grounding:** Responses should visually emphasize that they are grounded in documents. If `abstained` is true, render a specific warning UI (e.g., yellow alert box) explaining the `abstention_reason`.
3.  **Loading States:** Use skeletons for message generation, as financial retrieval and calculation can take several seconds.
