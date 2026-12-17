"use client";

import React, { useState, useEffect, useRef } from "react";
import { Activity, RotateCw, CheckCircle2, AlertCircle, X } from "lucide-react";
import { api } from "@/lib/api";

export function HealthBadge() {
  const [isOpen, setIsOpen] = useState(false);
  const [healthStatus, setHealthStatus] = useState<"ok" | "checking" | "unavailable">("checking");
  const [readyStatus, setReadyStatus] = useState<"ready" | "checking" | "not_ready">("checking");
  const [lastChecked, setLastChecked] = useState<Date | null>(null);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const lastRefocusTimeRef = useRef<number>(0);

  const fetchStatus = async () => {
    setIsRefreshing(true);
    try {
      const h = await api.getHealth();
      setHealthStatus(h.status === "ok" ? "ok" : "unavailable");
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

    const handleFocus = () => {
      const now = Date.now();
      if (now - lastRefocusTimeRef.current > 60000) {
        lastRefocusTimeRef.current = now;
        fetchStatus();
      }
    };

    window.addEventListener("focus", handleFocus);
    return () => window.removeEventListener("focus", handleFocus);
  }, []);

  return (
    <div className="relative">
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-surface-pure/90 border border-line text-xs font-medium text-ink hover:bg-canvas transition-colors shadow-xs"
        title="Check Backend Health & Readiness"
        aria-label="Backend connection status"
        aria-expanded={isOpen}
      >
        <span
          className={`w-2 h-2 rounded-full ${
            healthStatus === "ok"
              ? "bg-emerald-600"
              : healthStatus === "checking"
              ? "bg-amber-500 animate-pulse"
              : "bg-rose-600"
          }`}
        />
        <span className="hidden sm:inline">
          {healthStatus === "ok" ? "Connected" : healthStatus === "checking" ? "Checking" : "Unavailable"}
        </span>
        <span
          className={`w-1.5 h-1.5 rounded-full ${
            readyStatus === "ready" ? "bg-emerald-600" : "bg-rose-600"
          }`}
          title={readyStatus === "ready" ? "Database Ready" : "Database Not Ready"}
        />
      </button>

      {isOpen && (
        <div className="fixed left-4 right-4 top-20 sm:absolute sm:left-auto sm:right-0 sm:top-full sm:mt-2 sm:w-72 bg-surface rounded-2xl border border-line shadow-xl p-4 z-50 text-xs space-y-3 animate-in fade-in zoom-in-95 duration-100">
          <div className="flex items-center justify-between pb-2 border-b border-line">
            <span className="font-semibold text-ink flex items-center gap-1.5">
              <Activity size={14} className="text-ink-soft" />
              Backend Status
            </span>
            <button
              onClick={() => setIsOpen(false)}
              className="p-1 rounded-full hover:bg-black/5 text-ink-soft"
            >
              <X size={13} />
            </button>
          </div>

          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-ink-soft">API Endpoint (/health):</span>
              <span className="font-medium flex items-center gap-1">
                {healthStatus === "ok" ? (
                  <>
                    <CheckCircle2 size={13} className="text-emerald-600" />
                    <span className="text-emerald-700">Connected</span>
                  </>
                ) : (
                  <>
                    <AlertCircle size={13} className="text-rose-600" />
                    <span className="text-rose-700">Unavailable</span>
                  </>
                )}
              </span>
            </div>

            <div className="flex items-center justify-between">
              <span className="text-ink-soft">Database (/health/ready):</span>
              <span className="font-medium flex items-center gap-1">
                {readyStatus === "ready" ? (
                  <>
                    <CheckCircle2 size={13} className="text-emerald-600" />
                    <span className="text-emerald-700">Ready</span>
                  </>
                ) : (
                  <>
                    <AlertCircle size={13} className="text-rose-600" />
                    <span className="text-rose-700">Not Ready</span>
                  </>
                )}
              </span>
            </div>

            {lastChecked && (
              <div className="text-[10px] text-ink-soft pt-1">
                Last checked: {lastChecked.toLocaleTimeString()}
              </div>
            )}
          </div>

          <div className="pt-2 border-t border-line">
            <button
              onClick={fetchStatus}
              disabled={isRefreshing}
              className="w-full flex items-center justify-center gap-1.5 py-1.5 rounded-full bg-canvas hover:bg-black/5 text-ink font-medium text-xs transition-colors"
            >
              <RotateCw size={12} className={isRefreshing ? "animate-spin" : ""} />
              <span>Refresh status</span>
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
