"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { LayoutDashboard, MessageSquare, FileText, Calculator, Settings, AlertCircle, CheckCircle2 } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export function Sidebar() {
  const pathname = usePathname();
  const [health, setHealth] = useState<"checking" | "connected" | "offline">("checking");

  useEffect(() => {
    let isMounted = true;
    async function checkHealth() {
      try {
        await api.getHealth();
        if (isMounted) setHealth("connected");
      } catch (e) {
        if (isMounted) setHealth("offline");
      }
    }
    checkHealth();
    const interval = setInterval(checkHealth, 5000);
    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, []);

  const navItems = [
    { name: "Executive Overview", href: "/", icon: LayoutDashboard },
    { name: "Financial Copilot", href: "/ask", icon: MessageSquare },
    { name: "Document Vault", href: "/documents", icon: FileText },
    { name: "Calculations & Audit", href: "/calculations", icon: Calculator },
    { name: "Workspace Settings", href: "/settings", icon: Settings },
  ];

  return (
    <div className="w-64 bg-[#F8F8FC] flex flex-col h-full shrink-0 border-r border-[#E9E7F1]">
      {/* Brand & Logo Area */}
      <div className="p-6 flex items-center gap-3">
        <div className="w-10 h-10 rounded-2xl bg-gradient-to-tr from-[#6366F1] via-[#8B5CF6] to-[#EC4899] flex items-center justify-center text-white shadow-md shadow-indigo-500/20 ring-1 ring-white/40 shrink-0">
          <svg className="w-5 h-5 text-white" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
            <polyline points="22 7 13.5 15.5 8.5 10.5 2 17" />
            <polyline points="16 7 22 7 22 13" />
          </svg>
        </div>
        <div>
          <div className="flex items-center gap-1.5">
            <span className="font-bold text-[#111827] tracking-tight text-base leading-tight">EquiSense</span>
            <span className="text-[10px] font-extrabold uppercase px-1.5 py-0.2 rounded bg-[#EEF2FF] text-[#4F46E5] tracking-wider border border-[#E0E7FF]">AI</span>
          </div>
          <div className="text-[10px] text-[#777789] font-semibold tracking-wider uppercase">Financial Copilot</div>
        </div>
      </div>

      <nav className="flex-1 px-4 pt-2 space-y-1">
        <div className="text-[11px] font-bold text-[#777789] uppercase tracking-wider mb-3 px-3">Research Suite</div>
        {navItems.map((item) => {
          const isActive = pathname === item.href;
          return (
            <Link
              key={item.name}
              href={item.href}
              className={`flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-semibold transition-all ${
                isActive
                  ? "bg-white text-[#6366F1] shadow-xs border border-[#E9E7F1]"
                  : "text-[#777789] hover:bg-white/60 hover:text-[#191923]"
              }`}
            >
              <item.icon size={18} className={isActive ? "text-[#6366F1]" : "text-[#777789]"} />
              {item.name}
            </Link>
          );
        })}
      </nav>

      {/* Bottom SaaS Workspace Card */}
      <div className="p-4 space-y-3">
        <div className="bg-white rounded-2xl p-4 shadow-xs border border-[#E9E7F1] space-y-2.5">
          <div className="flex items-center justify-between">
            <span className="text-[10px] font-bold text-[#777789] uppercase tracking-wider">Engine Tier</span>
            <span className="text-[10px] font-semibold text-[#6D28D9] bg-[#F5F3FF] px-2 py-0.5 rounded-full border border-[#DDD6FE]">Enterprise</span>
          </div>
          <div>
            <div className="text-xs font-bold text-[#191923]">Multi-Document RAG</div>
            <div className="text-[11px] text-[#777789]">Verifiable Grounding · Qwen 27B</div>
          </div>
          <div className="pt-2 border-t border-[#F1F0F5] flex items-center justify-between text-xs">
            <div className="flex items-center gap-1.5 font-medium">
              {health === 'connected' ? (
                <>
                  <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
                  <span className="text-emerald-700 font-semibold text-[11px]">Engine Live</span>
                </>
              ) : health === 'offline' ? (
                <>
                  <span className="w-2 h-2 rounded-full bg-amber-500"></span>
                  <span className="text-amber-700 font-semibold text-[11px]">Connecting...</span>
                </>
              ) : (
                <>
                  <span className="w-2 h-2 rounded-full bg-gray-400 animate-spin"></span>
                  <span className="text-gray-500 text-[11px]">Checking...</span>
                </>
              )}
            </div>
            <span className="text-[10px] font-mono text-[#9CA3AF]">v1.4 · SEC</span>
          </div>
        </div>
      </div>
    </div>
  );
}
