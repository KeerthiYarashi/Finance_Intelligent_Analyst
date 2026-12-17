import { ChatRequest, ChatResponse, DocumentUploadResponse, SourceCitation } from "./types";
import { consumeSSE } from "./sse";
export type { ChatRequest, ChatResponse, DocumentUploadResponse, SourceCitation };

export interface HealthResponse {
  status: string;
  version?: string;
}

export interface ReadinessResponse {
  status: string;
  database?: string;
  error?: string;
}

// Prefer NEXT_PUBLIC_API_BASE_URL, fallback to localhost for development
const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
    this.name = "ApiError";
  }
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let errorMsg = res.statusText;
    try {
      const errorData = await res.json();
      if (errorData.detail && typeof errorData.detail === "string") {
        errorMsg = errorData.detail;
      } else if (errorData.detail?.error?.message) {
        errorMsg = errorData.detail.error.message;
      }
    } catch (e) {
      // Not JSON
    }
    throw new ApiError(res.status, errorMsg);
  }
  return res.json();
}

export const api = {
  async getHealth(): Promise<HealthResponse> {
    const res = await fetch(`${API_BASE_URL}/api/v1/health`);
    return handleResponse(res);
  },

  async getHealthReady(): Promise<ReadinessResponse> {
    const res = await fetch(`${API_BASE_URL}/api/v1/health/ready`);
    return handleResponse(res);
  },

  async chat(req: ChatRequest, signal?: AbortSignal): Promise<ChatResponse> {
    const res = await fetch(`${API_BASE_URL}/api/v1/chat`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(req),
      signal,
    });
    return handleResponse(res);
  },

  async chatStream(
    req: ChatRequest,
    callbacks: {
      onToken?: (token: string) => void;
      onStatus?: (message: string) => void;
      onMetadata?: (data: { conversation_id?: string; sources?: SourceCitation[]; calculations?: Record<string, any>; cached?: boolean }) => void;
      onDone?: (data: ChatResponse) => void;
      onError?: (err: Error) => void;
    },
    signal?: AbortSignal
  ): Promise<void> {
    const res = await fetch(`${API_BASE_URL}/api/v1/chat/stream`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(req),
      signal,
    });

    if (!res.ok) {
      let errorMsg = res.statusText;
      try {
        const errorData = await res.json();
        if (errorData.detail && typeof errorData.detail === "string") {
          errorMsg = errorData.detail;
        } else if (errorData.detail?.error?.message) {
          errorMsg = errorData.detail.error.message;
        }
      } catch (e) {
        // Non-JSON error
      }
      throw new ApiError(res.status, errorMsg);
    }

    if (!res.body) {
      throw new Error("No readable stream in response");
    }

    await consumeSSE(res.body, (data) => {
      if (data.type === "token") callbacks.onToken?.(String(data.token || ""));
      else if (data.type === "status") callbacks.onStatus?.(String(data.message || "Working…"));
      else if (data.type === "metadata") callbacks.onMetadata?.(data);
      else if (data.type === "done") callbacks.onDone?.(data as unknown as ChatResponse);
    });
  },

  async uploadDocument(
    file: File,
    workspaceId: string,
    companyId: string,
    signal?: AbortSignal
  ): Promise<DocumentUploadResponse> {
    const formData = new FormData();
    formData.append("workspace_id", workspaceId);
    formData.append("company_id", companyId);
    formData.append("file", file);

    const res = await fetch(`${API_BASE_URL}/api/v1/documents/upload`, {
      method: "POST",
      body: formData,
      signal,
    });
    return handleResponse(res);
  },

  async getDocuments(
    workspaceId?: string,
    companyId?: string
  ): Promise<Array<{
    document_id: string;
    filename: string;
    workspace_id: string;
    company_id: string;
    evidence_count: number;
    chunks_count: number;
    created_at?: string;
    status: string;
  }>> {
    const params = new URLSearchParams();
    if (workspaceId) params.append("workspace_id", workspaceId);
    if (companyId) params.append("company_id", companyId);
    const url = `${API_BASE_URL}/api/v1/documents?${params.toString()}`;
    const res = await fetch(url);
    return handleResponse(res);
  },
};
