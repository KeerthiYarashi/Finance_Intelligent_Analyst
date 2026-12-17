"use client";

import React, { useState, useEffect } from "react";
import { useSettings } from "@/components/SettingsContext";
import { useChat } from "@/components/ChatContext";
import { useDocuments } from "@/components/DocumentContext";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/api";

import { 
  Building2, 
  RotateCw, 
  CheckCircle2, 
  AlertCircle, 
  ShieldAlert, 
  Lock, 
  Clock, 
  Database, 
  Trash2, 
  Copy, 
  Check, 
  ExternalLink 
} from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { StatusBadge, MicroTag } from "@/components/ui/StatusBadge";
import { Modal } from "@/components/ui/Modal";
import { CopyButton } from "@/components/ui/CopyButton";

export default function SettingsPage() {
  const { workspaceId, companyId, setWorkspaceId, setCompanyId, isLoaded } = useSettings();
  const { conversationId, clearChat } = useChat();
  const { clearDocuments } = useDocuments();
  const { toast } = useToast();

  // Local form inputs
  const [localWs, setLocalWs] = useState(workspaceId || "");
  const [localComp, setLocalComp] = useState(companyId || "");
  const [showScopeChangeConfirm, setShowScopeChangeConfirm] = useState(false);

  // Connection testing
  const [isTesting, setIsTesting] = useState(false);
  const [testHealth, setTestHealth] = useState<string | null>(null);
  const [testReady, setTestReady] = useState<string | null>(null);
  const [testTime, setTestTime] = useState<string | null>(null);

  // Session clear modals
  const [clearTarget, setClearTarget] = useState<"chat" | "uploads" | "all" | null>(null);

  useEffect(() => {
    if (isLoaded) {
      setLocalWs(workspaceId);
      setLocalComp(companyId);
    }
  }, [workspaceId, companyId, isLoaded]);

  const handleSaveScope = (e: React.FormEvent) => {
    e.preventDefault();
    if (localWs.trim() !== workspaceId || localComp.trim() !== companyId) {
      setShowScopeChangeConfirm(true);
    }
  };

  const confirmScopeChange = () => {
    setWorkspaceId(localWs.trim());
    setCompanyId(localComp.trim());
    clearChat();
    toast("Scope updated and new chat session started", "success");
  };

  const resetToDemoDefaults = () => {
    const defaultWs = process.env.NEXT_PUBLIC_DEMO_WORKSPACE_ID || "workspace_default";
    const defaultComp = process.env.NEXT_PUBLIC_DEMO_COMPANY_ID || "microsoft";
    setLocalWs(defaultWs);
    setLocalComp(defaultComp);
    setWorkspaceId(defaultWs);
    setCompanyId(defaultComp);
    clearChat();
    toast("Reset scope to demo defaults", "info");
  };

  const handleTestConnection = async () => {
    setIsTesting(true);
    try {
      const h = await api.getHealth();
      setTestHealth(`Connected (Status: ${h.status}${h.version ? `, Version: ${h.version}` : ""})`);
    } catch (e: any) {
      setTestHealth(`Error: ${e.message || "Failed to reach /health"}`);
    }

    try {
      const r = await api.getHealthReady();
      setTestReady(`Ready (Status: ${r.status}, Database: ${r.database || "connected"})`);
    } catch (e: any) {
      setTestReady(`Error: ${e.message || "Database disconnected"}`);
    }

    setTestTime(new Date().toLocaleTimeString());
    setIsTesting(false);
  };

  const handleClearSession = () => {
    if (clearTarget === "chat") {
      clearChat();
      toast("Chat history cleared", "info");
    } else if (clearTarget === "uploads") {
      clearDocuments();
      toast("Uploads session list cleared", "info");
    } else if (clearTarget === "all") {
      clearChat();
      clearDocuments();
      toast("All browser session data cleared", "info");
    }
    setClearTarget(null);
  };

  const apiBaseUrl = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";
  const chatTimeoutMs = process.env.NEXT_PUBLIC_CHAT_TIMEOUT_MS || "120000";
  const uploadTimeoutMs = process.env.NEXT_PUBLIC_UPLOAD_TIMEOUT_MS || "300000";

  return (
    <div className="space-y-8 w-full min-w-0">
      {/* Header */}
      <div className="space-y-1">
        <h1 className="text-3xl sm:text-4xl font-light tracking-tight text-ink">
          Settings
        </h1>
        <p className="text-xs sm:text-sm text-ink-soft leading-relaxed max-w-xl">
          Configure active scope partitions, inspect backend connectivity, and manage session-only caches.
        </p>
      </div>

      {/* 1. Workspace Scope (#scope) */}
      <Card id="scope" className="space-y-6 bg-surface">
        <div className="flex items-center justify-between pb-3 border-b border-line">
          <div className="space-y-0.5">
            <h3 className="text-base font-semibold text-ink">1. Workspace Scope</h3>
            <p className="text-xs text-ink-soft">
              Selects the document scope and company partition for this session.
            </p>
          </div>
          <MicroTag variant="lime">Demo scope, not authentication</MicroTag>
        </div>

        <form onSubmit={handleSaveScope} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-ink">Workspace ID</label>
              <input
                type="text"
                value={localWs}
                onChange={(e) => setLocalWs(e.target.value)}
                placeholder="e.g. workspace_default"
                required
                className="w-full px-3.5 py-2.5 rounded-2xl bg-surface-pure border border-line text-xs font-mono text-ink focus:outline-none focus:ring-1 focus:ring-ink"
              />
            </div>

            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-ink">Company ID</label>
              <input
                type="text"
                value={localComp}
                onChange={(e) => setLocalComp(e.target.value)}
                placeholder="e.g. msft"
                required
                className="w-full px-3.5 py-2.5 rounded-2xl bg-surface-pure border border-line text-xs font-mono text-ink focus:outline-none focus:ring-1 focus:ring-ink"
              />
            </div>
          </div>

          <div className="flex items-center gap-3 pt-2">
            <Button
              type="submit"
              variant="primary-lime"
              className="text-xs py-2 px-5 h-9 font-semibold"
            >
              Save scope
            </Button>
            <Button
              type="button"
              variant="outline"
              onClick={resetToDemoDefaults}
              className="text-xs py-2 px-4 h-9 bg-surface-pure"
            >
              Reset to demo defaults
            </Button>
          </div>
        </form>
      </Card>

      {/* 2. Connection Settings */}
      <Card className="space-y-5 bg-surface">
        <div className="space-y-0.5 pb-3 border-b border-line">
          <h3 className="text-base font-semibold text-ink">2. Connection</h3>
          <p className="text-xs text-ink-soft">
            Configured FastAPI backend endpoints and runtime readiness.
          </p>
        </div>

        <div className="space-y-3">
          <div className="flex items-center justify-between p-3 rounded-2xl bg-surface-pure border border-line text-xs">
            <span className="text-ink-soft">API Base URL:</span>
            <div className="flex items-center gap-2">
              <code className="font-mono text-ink bg-canvas px-2 py-0.5 rounded">{apiBaseUrl}</code>
              <CopyButton text={apiBaseUrl} label="Copy URL" copiedLabel="Copied" />
            </div>
          </div>

          <div className="pt-1">
            <Button
              variant="outline"
              onClick={handleTestConnection}
              loading={isTesting}
              className="text-xs py-2 px-4 h-9 bg-surface-pure"
              icon={<RotateCw size={13} />}
            >
              Test connection
            </Button>
          </div>

          {(testHealth || testReady) && (
            <div className="p-3.5 rounded-2xl bg-canvas border border-line space-y-1.5 text-xs font-mono text-ink">
              {testHealth && <div>Health: {testHealth}</div>}
              {testReady && <div>Readiness: {testReady}</div>}
              {testTime && <div className="text-ink-soft text-[10px]">Checked at: {testTime}</div>}
            </div>
          )}
        </div>
      </Card>

      {/* 3. Request Timeouts */}
      <Card className="space-y-4 bg-surface">
        <div className="space-y-0.5 pb-3 border-b border-line">
          <h3 className="text-base font-semibold text-ink">3. Request Timeouts</h3>
          <p className="text-xs text-ink-soft">
            Configured client-side AbortController timeouts (read-only from environment variables).
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
          <div className="p-3 rounded-2xl bg-surface-pure border border-line flex items-center justify-between">
            <span className="text-ink-soft">Chat Timeout:</span>
            <span className="font-mono font-bold text-ink">{Number(chatTimeoutMs) / 1000}s</span>
          </div>
          <div className="p-3 rounded-2xl bg-surface-pure border border-line flex items-center justify-between">
            <span className="text-ink-soft">Upload Timeout:</span>
            <span className="font-mono font-bold text-ink">{Number(uploadTimeoutMs) / 1000}s</span>
          </div>
        </div>
      </Card>

      {/* 4. Session Data Controls */}
      <Card className="space-y-4 bg-surface">
        <div className="space-y-0.5 pb-3 border-b border-line">
          <h3 className="text-base font-semibold text-ink">4. Session Data Controls</h3>
          <p className="text-xs text-ink-soft">
            Clear in-memory and tab-scoped history. Does not delete data from the backend database.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Button
            variant="outline"
            onClick={() => setClearTarget("chat")}
            className="text-xs py-2 px-3.5 h-9 bg-surface-pure"
          >
            Clear chat history
          </Button>

          <Button
            variant="outline"
            onClick={() => setClearTarget("uploads")}
            className="text-xs py-2 px-3.5 h-9 bg-surface-pure"
          >
            Clear uploads list
          </Button>

          <Button
            variant="outline"
            onClick={() => setClearTarget("all")}
            className="text-xs py-2 px-3.5 h-9 bg-surface-pure border-rose-300 text-rose-800 hover:bg-rose-50"
          >
            Clear all session data
          </Button>
        </div>
      </Card>

      {/* 5. Conversation Details */}
      <Card className="space-y-3 bg-surface">
        <div className="space-y-0.5 pb-3 border-b border-line">
          <h3 className="text-base font-semibold text-ink">5. Conversation Details</h3>
          <p className="text-xs text-ink-soft">Active short-term session tracking identifier.</p>
        </div>

        <div className="p-3.5 rounded-2xl bg-surface-pure border border-line flex items-center justify-between text-xs font-mono">
          <span className="text-ink-soft">Conversation ID:</span>
          {conversationId ? (
            <div className="flex items-center gap-2">
              <span className="font-bold text-ink">{conversationId}</span>
              <CopyButton text={conversationId} label="Copy ID" copiedLabel="Copied" />
            </div>
          ) : (
            <span className="text-ink-soft italic">No active conversation</span>
          )}
        </div>
      </Card>

      {/* 6. Privacy & Security Notes */}
      <div className="p-4 rounded-3xl bg-canvas border border-line text-xs text-ink-soft space-y-1.5 leading-relaxed">
        <div className="font-bold text-ink flex items-center gap-1.5">
          <ShieldAlert size={15} />
          <span>Privacy & Security Notice</span>
        </div>
        <p>
          Client-provided workspace and company IDs choose a data partition; they are not authentication or tenant isolation. Confidential enterprise documents require production authorization and encrypted tenant boundaries. The frontend never stores raw document contents in browser storage.
        </p>
      </div>

      {/* 7. Coming Later (Disabled rows) */}
      <Card className="space-y-3 bg-surface">
        <div className="space-y-0.5 pb-2 border-b border-line">
          <h3 className="text-base font-semibold text-ink">7. Coming Later</h3>
          <p className="text-xs text-ink-soft">Upcoming backend features currently marked disabled.</p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
          {[
            { label: "Sign-in and roles", tooltip: "Requires backend authentication" },
            { label: "Persistent conversation history", tooltip: "Requires server-side session persistence" },
            { label: "Document library and status", tooltip: "Requires document management API" },
            { label: "Delete documents", tooltip: "Requires delete endpoint" },
            { label: "Answer feedback (thumbs up/down)", tooltip: "Requires feedback collection endpoint" },
            { label: "Document direct viewer URL", tooltip: "Requires document viewer endpoint" },
          ].map((item, idx) => (
            <div
              key={idx}
              title={item.tooltip}
              className="p-3 rounded-2xl bg-canvas/60 border border-line/60 flex items-center justify-between text-ink-soft/50 cursor-not-allowed select-none"
            >
              <span>{item.label}</span>
              <Lock size={12} />
            </div>
          ))}
        </div>
      </Card>

      {/* 8. About */}
      <div className="text-center space-y-1 text-xs text-ink-soft pt-4 pb-8">
        <div className="flex items-center justify-center gap-2">
          <span className="font-bold text-ink">Finance Intelligent Analyst</span>
          <MicroTag variant="lime">v1.0.0</MicroTag>
        </div>
        <p>Evidence-grounded financial research and filings analysis platform</p>
      </div>

      {/* Modals */}
      <Modal
        isOpen={showScopeChangeConfirm}
        onClose={() => setShowScopeChangeConfirm(false)}
        title="Change workspace scope?"
        description="Changing your active scope clears current conversation messages and starts a fresh research session."
        confirmLabel="Change and start new"
        cancelLabel="Cancel"
        onConfirm={confirmScopeChange}
      />

      <Modal
        isOpen={clearTarget !== null}
        onClose={() => setClearTarget(null)}
        title={`Clear ${clearTarget === "chat" ? "chat history" : clearTarget === "uploads" ? "uploads list" : "all session data"}?`}
        description="This action removes session records stored in this browser tab. It does not delete files or embeddings on the backend server."
        confirmLabel="Confirm Clear"
        cancelLabel="Cancel"
        onConfirm={handleClearSession}
        isDestructive={true}
      />
    </div>
  );
}
