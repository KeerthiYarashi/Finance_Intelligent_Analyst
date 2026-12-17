"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowUpRight, Lock, Mail, ShieldAlert, Sparkles, Activity } from "lucide-react";
import { useSettings } from "@/components/SettingsContext";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { StatusBadge, MicroTag } from "@/components/ui/StatusBadge";
import { FeatureStrip } from "@/components/ui/FeatureStrip";
import { api } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const { workspaceId, companyId, setWorkspaceId, setCompanyId } = useSettings();

  const [wsInput, setWsInput] = useState(workspaceId || "workspace_default");
  const [compInput, setCompInput] = useState(companyId || "microsoft");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [showBackendTest, setShowBackendTest] = useState(false);
  const [testResult, setTestResult] = useState<string | null>(null);
  const [isTesting, setIsTesting] = useState(false);

  const isFormValid = wsInput.trim().length > 0 && compInput.trim().length > 0;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!isFormValid || isLoading) return;

    setIsLoading(true);
    setError(null);

    const trimmedWs = wsInput.trim();
    const trimmedComp = compInput.trim();

    try {
      // Ping /health once
      await api.getHealth();
      setWorkspaceId(trimmedWs);
      setCompanyId(trimmedComp);
      router.push("/overview");
    } catch (err: any) {
      // Even if health check fails, save scope and allow entering with note
      setWorkspaceId(trimmedWs);
      setCompanyId(trimmedComp);
      router.push("/overview");
    } finally {
      setIsLoading(false);
    }
  };

  const handleTestConnection = async () => {
    setIsTesting(true);
    setTestResult(null);
    try {
      const res = await api.getHealth();
      setTestResult(`Connected (Status: ${res.status}${res.version ? `, Version: ${res.version}` : ""})`);
    } catch (e: any) {
      setTestResult(`Failed to connect: ${e.message || "Backend offline"}`);
    } finally {
      setIsTesting(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col justify-between py-12 px-4 max-w-4xl mx-auto space-y-12">
      {/* Top Hero Section */}
      <div className="text-center space-y-4 pt-6">
        <div className="flex justify-center">
          <StatusBadge label="Demo workspace access" status="neutral" />
        </div>

        <h1 className="text-4xl sm:text-6xl font-light tracking-tight text-ink">
          Welcome to Finance <span className="font-bold text-ink">Analyst</span>
        </h1>

        <p className="text-sm sm:text-base text-ink-soft max-w-xl mx-auto leading-relaxed">
          Ask questions about your financial documents and verify every answer against verifiable evidence.
        </p>
      </div>

      {/* Form Card */}
      <div className="max-w-md w-full mx-auto">
        <Card className="p-7 space-y-6 bg-surface border-line">
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <label className="text-xs font-semibold text-ink">Workspace ID</label>
                <MicroTag variant="lime">Demo default</MicroTag>
              </div>
              <input
                type="text"
                value={wsInput}
                onChange={(e) => setWsInput(e.target.value)}
                placeholder="e.g. workspace_default"
                required
                className="w-full px-3.5 py-2.5 rounded-2xl bg-surface-pure border border-line text-xs font-mono text-ink placeholder:text-ink-soft/50 focus:outline-none focus:ring-2 focus:ring-ink focus:border-transparent transition-all"
              />
              <p className="text-[11px] text-ink-soft">Selects the document scope for this session</p>
            </div>

            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <label className="text-xs font-semibold text-ink">Company ID</label>
                <MicroTag variant="lime">Demo default</MicroTag>
              </div>
              <input
                type="text"
                value={compInput}
                onChange={(e) => setCompInput(e.target.value)}
                placeholder="e.g. msft"
                required
                className="w-full px-3.5 py-2.5 rounded-2xl bg-surface-pure border border-line text-xs font-mono text-ink placeholder:text-ink-soft/50 focus:outline-none focus:ring-2 focus:ring-ink focus:border-transparent transition-all"
              />
              <p className="text-[11px] text-ink-soft">Filters financial filings and disclosures</p>
            </div>

            {error && (
              <div className="p-3 rounded-2xl bg-rose-50 border border-rose-200 text-xs text-rose-800">
                {error}
              </div>
            )}

            <Button
              type="submit"
              variant="primary-lime"
              disabled={!isFormValid}
              loading={isLoading}
              className="w-full text-xs font-bold py-3 mt-2"
              icon={<ArrowUpRight size={15} />}
            >
              Enter workspace
            </Button>
          </form>

          {/* Scope notice */}
          <div className="p-3.5 rounded-2xl bg-canvas border border-line flex items-start gap-2.5 text-xs text-ink-soft">
            <ShieldAlert size={16} className="text-ink-soft shrink-0 mt-0.5" />
            <p className="text-[11px] leading-relaxed">
              Workspace and company IDs choose a data scope. They are not passwords and do not secure your data.
            </p>
          </div>

          {/* Disabled Future Auth Rows */}
          <div className="space-y-2 pt-2 border-t border-line">
            <button
              disabled
              title="Requires backend authentication (not available yet)"
              className="w-full flex items-center justify-center gap-2 py-2 px-3 rounded-full bg-canvas/60 text-ink-soft/50 text-xs font-medium border border-line/60 cursor-not-allowed"
            >
              <Lock size={12} />
              <span>Continue with SSO (Coming later)</span>
            </button>
            <button
              disabled
              title="Requires backend authentication (not available yet)"
              className="w-full flex items-center justify-center gap-2 py-2 px-3 rounded-full bg-canvas/60 text-ink-soft/50 text-xs font-medium border border-line/60 cursor-not-allowed"
            >
              <Mail size={12} />
              <span>Sign in with email (Coming later)</span>
            </button>
          </div>

          {/* Connection Test Panel */}
          <div className="text-center pt-2">
            <button
              type="button"
              onClick={() => setShowBackendTest(!showBackendTest)}
              className="text-[11px] text-ink-soft hover:text-ink underline transition-colors"
            >
              Backend unreachable?
            </button>

            {showBackendTest && (
              <div className="mt-3 p-3 rounded-2xl bg-canvas border border-line text-left text-xs space-y-2 animate-in fade-in duration-100">
                <div className="text-[11px] text-ink-soft">
                  Configured API: <code className="font-mono">{process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000"}</code>
                </div>
                <Button
                  variant="outline"
                  onClick={handleTestConnection}
                  loading={isTesting}
                  className="w-full text-xs py-1.5 h-8 bg-surface-pure"
                >
                  Test connection
                </Button>
                {testResult && (
                  <p className="text-[11px] font-mono text-ink-soft pt-1">{testResult}</p>
                )}
              </div>
            )}
          </div>
        </Card>
      </div>

      {/* Feature Strip */}
      <FeatureStrip />

      {/* Footer Slogan */}
      <div className="text-center text-xs text-ink-soft pb-4">
        Finance Intelligent Analyst · Autonomous evidence-grounded financial intelligence
      </div>
    </div>
  );
}
