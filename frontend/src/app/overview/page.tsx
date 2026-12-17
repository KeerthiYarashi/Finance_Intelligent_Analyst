"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { 
  ArrowUpRight, 
  MessageSquare, 
  UploadCloud, 
  RotateCw, 
  FileText, 
  CheckCircle2, 
  AlertCircle, 
  BarChart3, 
  ShieldCheck, 
  Calculator,
  Activity
} from "lucide-react";
import { useSettings } from "@/components/SettingsContext";
import { useDocuments } from "@/components/DocumentContext";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/Button";
import { Card, HighlightCard } from "@/components/ui/Card";
import { StatusBadge, MicroTag } from "@/components/ui/StatusBadge";
import { EmptyState } from "@/components/ui/Skeleton";

export default function OverviewPage() {
  const router = useRouter();
  const { workspaceId, companyId } = useSettings();
  const { documents } = useDocuments();

  // Greeting by time of day (computed in useEffect to avoid prerender clock skew)
  const [greeting, setGreeting] = useState("Welcome");

  useEffect(() => {
    const hour = new Date().getHours();
    if (hour < 12) setGreeting("Good morning");
    else if (hour < 17) setGreeting("Good afternoon");
    else setGreeting("Good evening");
  }, []);

  // System status
  const [healthStatus, setHealthStatus] = useState<"connected" | "checking" | "unavailable">("checking");
  const [readyStatus, setReadyStatus] = useState<"ready" | "checking" | "not_ready">("checking");
  const [lastChecked, setLastChecked] = useState<Date | null>(null);
  const [isRefreshing, setIsRefreshing] = useState(false);

  const fetchStatus = async () => {
    setIsRefreshing(true);
    try {
      const h = await api.getHealth();
      setHealthStatus(h.status === "ok" ? "connected" : "unavailable");
    } catch {
      setHealthStatus("unavailable");
    }

    try {
      const r = await api.getHealthReady();
      setReadyStatus(r.status === "ready" ? "ready" : "not_ready");
    } catch {
      setReadyStatus("not_ready");
    }

    setLastChecked(new Date());
    setIsRefreshing(false);
  };

  useEffect(() => {
    fetchStatus();
  }, []);

  const suggestedTasks = [
    {
      title: "Summarize a report",
      desc: "Synthesize the core results, risks, and guidance from the latest filing.",
      prompt: "Summarize the primary revenue drivers and segment performance from the latest report.",
      icon: <FileText size={16} strokeWidth={1.75} />,
    },
    {
      title: "Compare periods",
      desc: "Highlight financial variance and line-item changes across quarters.",
      prompt: "Compare Microsoft revenue and cloud growth between FY26 Q1 and FY26 Q2.",
      icon: <BarChart3 size={16} strokeWidth={1.75} />,
    },
    {
      title: "Verify a figure",
      desc: "Audit specific reported numbers against textual SEC footnote disclosures.",
      prompt: "Verify operating margin and segment growth disclosures in the latest 10-Q filing.",
      icon: <ShieldCheck size={16} strokeWidth={1.75} />,
    },
    {
      title: "Calculate a change",
      desc: "Run deterministic Python arithmetic on retrieved filing metrics.",
      prompt: "Calculate the percentage change in cloud revenue from Q1 to Q2 based on reported figures.",
      icon: <Calculator size={16} strokeWidth={1.75} />,
    },
  ];

  return (
    <div className="overview-workspace space-y-8 w-full min-w-0">
      {/* Hero Pattern */}
      <div className="space-y-3 pt-2">
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge label="Evidence-Grounded Intelligence" status="neutral" />
          <MicroTag variant="lime">{companyId ? companyId.toUpperCase() : "Active Scope"}</MicroTag>
        </div>

        <div className="text-xs font-semibold text-ink-soft uppercase tracking-wider">
          {greeting}
        </div>

        <h1 className="max-w-5xl text-[clamp(1.875rem,3.2vw,3.5rem)] leading-[1.12] font-light tracking-tight text-ink text-balance">
          What would you like to understand about your <span className="font-bold text-ink">financial documents?</span>
        </h1>

        <p className="text-sm sm:text-base text-ink-soft max-w-2xl leading-relaxed">
          Ask questions across disclosures, compute verified line-item changes, and audit evidence sources.
        </p>
      </div>

      {/* Two Action Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 lg:gap-6">
        {/* HighlightCard for Ask */}
        <HighlightCard className="flex flex-col justify-between space-y-6">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-bold text-ink uppercase tracking-wider">Primary Action</span>
              <MicroTag variant="lime">Interactive Chat</MicroTag>
            </div>
            <h3 className="text-lg font-bold text-ink">Ask Finance AI</h3>
            <p className="text-xs text-ink leading-relaxed">
              Ask about reporting periods, figures, and disclosures in your documents.
            </p>
          </div>

          <Link href="/ask">
            <Button
              variant="primary-lime"
              className="w-full text-xs py-2.5 h-10 font-bold"
              icon={<ArrowUpRight size={14} />}
            >
              Start a conversation
            </Button>
          </Link>
        </HighlightCard>

        {/* Regular Card for Upload */}
        <Card className="flex flex-col justify-between space-y-6 bg-surface">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-bold text-ink uppercase tracking-wider">Document Ingestion</span>
              <MicroTag variant="neutral">Upload & Index</MicroTag>
            </div>
            <h3 className="text-lg font-bold text-ink">Upload a financial document</h3>
            <p className="text-xs text-ink-soft leading-relaxed">
              Process a report or image (.pdf, .docx, .pptx, .jpg, .jpeg, .png, .webp) and inspect the returned indexing results.
            </p>
          </div>

          <Link href="/documents">
            <Button
              variant="outline"
              className="w-full text-xs py-2.5 h-10 font-semibold bg-surface-pure"
              icon={<UploadCloud size={14} />}
            >
              Upload document
            </Button>
          </Link>
        </Card>
      </div>

      {/* Suggested Tasks */}
      <div className="space-y-3">
        <h3 className="text-sm font-semibold text-ink uppercase tracking-wider">Suggested tasks</h3>
        <div className="grid grid-cols-1 sm:grid-cols-2 2xl:grid-cols-4 gap-4">
          {suggestedTasks.map((t, idx) => (
            <button
              key={idx}
              onClick={() => {
                router.push(`/ask?prompt=${encodeURIComponent(t.prompt)}`);
              }}
              className="min-w-0 p-5 rounded-2xl bg-surface border border-line hover:border-ink hover:shadow-xs transition-all duration-150 flex flex-col justify-between group space-y-3 text-left"
            >
              <div className="flex items-center justify-between w-full">
                <div className="flex items-center gap-2 text-xs font-semibold text-ink">
                  <span className="w-7 h-7 rounded-full bg-pink border border-line flex items-center justify-center text-ink shrink-0 group-hover:scale-105 transition-transform">
                    {t.icon}
                  </span>
                  <span>{t.title}</span>
                </div>
                <ArrowUpRight size={14} className="text-ink-soft group-hover:text-ink transition-colors" />
              </div>
              <p className="text-sm text-ink-soft leading-relaxed">
                {t.desc}
              </p>
            </button>
          ))}
        </div>
      </div>

      {/* Recent Uploads & System Status Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        {/* Recent Uploads (Session Only) */}
        <Card className="space-y-4 bg-surface">
          <div className="flex items-center justify-between">
            <div className="space-y-0.5">
              <h4 className="text-xs font-bold text-ink uppercase tracking-wider">
                Recent uploads
              </h4>
              <p className="text-[11px] text-ink-soft">Session only</p>
            </div>
            <MicroTag variant="neutral">{documents.length}</MicroTag>
          </div>

          {documents.length === 0 ? (
            <div className="py-8 text-center text-xs text-ink-soft border border-dashed border-line rounded-2xl">
              No documents uploaded in this session.
            </div>
          ) : (
            <div className="space-y-2 divide-y divide-line">
              {documents.slice(0, 3).map((d) => (
                <div key={d.id} className="pt-2 flex items-center justify-between text-xs">
                  <span className="font-medium text-ink truncate max-w-[180px]">{d.name}</span>
                  <span className="text-[10px] font-mono text-ink-soft">{d.response.status}</span>
                </div>
              ))}
            </div>
          )}
        </Card>

        {/* System Status Card */}
        <Card className="space-y-4 bg-surface">
          <div className="flex items-center justify-between">
            <div className="space-y-0.5">
              <h4 className="text-xs font-bold text-ink uppercase tracking-wider">
                System status
              </h4>
              <p className="text-[11px] text-ink-soft">Verified backend endpoints</p>
            </div>
            <button
              onClick={fetchStatus}
              disabled={isRefreshing}
              className="p-1.5 rounded-full hover:bg-canvas text-ink-soft hover:text-ink transition-colors"
              title="Refresh status"
            >
              <RotateCw size={13} className={isRefreshing ? "animate-spin" : ""} />
            </button>
          </div>

          <div className="space-y-2.5 text-xs">
            <div className="p-3 rounded-2xl bg-surface-pure border border-line flex items-center justify-between">
              <span className="text-ink font-medium">API Reachable (/health)</span>
              <span className="flex items-center gap-1.5 font-semibold">
                {healthStatus === "connected" ? (
                  <>
                    <CheckCircle2 size={13} className="text-emerald-600" />
                    <span className="text-emerald-700">Online</span>
                  </>
                ) : (
                  <>
                    <AlertCircle size={13} className="text-rose-600" />
                    <span className="text-rose-700">Offline</span>
                  </>
                )}
              </span>
            </div>

            <div className="p-3 rounded-2xl bg-surface-pure border border-line flex items-center justify-between">
              <span className="text-ink font-medium">Dependencies (/health/ready)</span>
              <span className="flex items-center gap-1.5 font-semibold">
                {readyStatus === "ready" ? (
                  <>
                    <CheckCircle2 size={13} className="text-emerald-600" />
                    <span className="text-emerald-700">Ready</span>
                  </>
                ) : (
                  <>
                    <AlertCircle size={13} className="text-rose-600" />
                    <span className="text-rose-700">Not ready</span>
                  </>
                )}
              </span>
            </div>

            {lastChecked && (
              <p className="text-[10px] text-ink-soft text-right">
                Checked: {lastChecked.toLocaleTimeString()}
              </p>
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}
