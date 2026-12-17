"use client";

import React from "react";
import Link from "next/link";
import { useSettings } from "./SettingsContext";
import { 
  Sparkles, 
  Search, 
  ShieldCheck, 
  Settings as SettingsIcon, 
  Bell, 
  ChevronRight,
  Building2,
  Database
} from "lucide-react";

export function Navbar() {
  const { workspaceId, companyId } = useSettings();

  return (
    <header className="h-16 bg-white/80 backdrop-blur-md border-b border-[#E9E7F1] flex items-center justify-between px-6 shrink-0 shadow-xs z-20">
      {/* Left: SaaS Breadcrumb & Context */}
      <div className="flex items-center gap-3">
        <div className="flex items-center gap-1.5 text-xs text-[#777789] font-medium">
          <Link href="/" className="hover:text-[#6366F1] transition-colors flex items-center gap-1">
            <Building2 size={14} className="text-[#8B5CF6]" />
            <span>Enterprise Intelligence</span>
          </Link>
          <ChevronRight size={13} className="text-[#B0B0C0]" />
          <span className="text-[#191923] font-semibold flex items-center gap-1">
            Financial Copilot
          </span>
        </div>

        {/* Active Workspace / Company Tag */}
        <div className="hidden sm:flex items-center gap-1.5 px-2.5 py-1 bg-[#F5F3FF] border border-[#DDD6FE] rounded-lg text-xs font-semibold text-[#6D28D9]">
          <span className="w-1.5 h-1.5 rounded-full bg-[#8B5CF6] animate-pulse"></span>
          <span>{companyId ? companyId.toUpperCase() : "LIVE"}</span>
          <span className="text-[#C4B5FD]">/</span>
          <span className="font-mono text-[11px] text-[#7C3AED]">{workspaceId || "live_test_ws"}</span>
        </div>
      </div>

      {/* Center: Command Palette Trigger */}
      <div className="hidden md:flex items-center w-72">
        <div className="w-full flex items-center gap-2.5 px-3 py-1.5 bg-[#F8F8FC] border border-[#E9E7F1] rounded-xl text-xs text-[#777789] hover:border-[#8B5CF6] transition-colors cursor-pointer shadow-xs">
          <Search size={14} className="text-[#8B5CF6]" />
          <span className="flex-1 truncate">Search filings or metrics...</span>
          <kbd className="px-1.5 py-0.5 text-[10px] font-mono bg-white border border-[#E9E7F1] rounded shadow-xs text-[#777789]">⌘K</kbd>
        </div>
      </div>

      {/* Right: Engine Status & User Profile */}
      <div className="flex items-center gap-3">
        {/* Grounding Engine Indicator */}
        <div className="flex items-center gap-2 px-3 py-1 bg-[#F0FDF4] border border-[#BBF7D0] rounded-full text-xs font-semibold text-[#166534] shadow-xs">
          <ShieldCheck size={14} className="text-[#16A34A]" />
          <span className="hidden lg:inline">Verified Grounding</span>
          <span className="w-2 h-2 rounded-full bg-[#22C55E]"></span>
        </div>

        {/* Quick Settings Icon */}
        <Link
          href="/settings"
          className="w-9 h-9 flex items-center justify-center rounded-xl border border-[#E9E7F1] text-[#777789] hover:text-[#6366F1] hover:bg-[#F8F8FC] transition-colors"
          title="Workspace Settings"
        >
          <SettingsIcon size={16} />
        </Link>

        {/* User Profile Pill */}
        <div className="flex items-center gap-2 pl-2 border-l border-[#E9E7F1]">
          <div className="w-8 h-8 rounded-full bg-gradient-to-tr from-[#6366F1] via-[#8B5CF6] to-[#EC4899] flex items-center justify-center text-white text-xs font-bold shadow-xs">
            FA
          </div>
          <div className="hidden xl:block text-left">
            <div className="text-xs font-bold text-[#191923] leading-tight">Financial Analyst</div>
            <div className="text-[10px] font-medium text-[#777789]">Enterprise Pro</div>
          </div>
        </div>
      </div>
    </header>
  );
}
