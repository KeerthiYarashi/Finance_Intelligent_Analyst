"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { MessageSquare, Plus, LogOut, Menu, X } from "lucide-react";
import { useSettings } from "@/components/SettingsContext";
import { useChat } from "@/components/ChatContext";
import { HealthBadge } from "./HealthBadge";
import { Modal } from "@/components/ui/Modal";

export function PillNav() {
  const pathname = usePathname();
  const router = useRouter();
  const { workspaceId, companyId, setWorkspaceId, setCompanyId } = useSettings();
  const { clearChat, isLoading } = useChat();

  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [showNewChatConfirm, setShowNewChatConfirm] = useState(false);
  const [showLeaveConfirm, setShowLeaveConfirm] = useState(false);

  const navItems = [
    { label: "Overview", href: "/overview" },
    { label: "Ask Finance AI", href: "/ask" },
    { label: "Documents", href: "/documents" },
    { label: "Calculations", href: "/calculations" },
    { label: "Settings", href: "/settings" },
  ];

  const handleNewChatClick = () => {
    if (isLoading) {
      setShowNewChatConfirm(true);
    } else {
      clearChat();
      router.push("/ask");
    }
  };

  const handleConfirmNewChat = () => {
    clearChat();
    router.push("/ask");
  };

  const handleConfirmLeave = () => {
    setWorkspaceId("");
    setCompanyId("");
    clearChat();
    sessionStorage.clear();
    router.push("/login");
  };

  // If on login page, don't show the full nav items
  const isLoginPage = pathname === "/login";

  return (
    <>
      <header className="sticky top-0 z-40 w-full border-b border-line bg-surface-pure/95 backdrop-blur-md">
        <nav aria-label="Main navigation" className="workspace-nav flex min-h-18 items-center justify-between gap-3 py-3">
          {/* Logo */}
          <Link
            href="/overview"
            className="flex shrink-0 items-center gap-2 py-1 text-ink group"
          >
            <div className="w-7 h-7 rounded-full bg-lime border border-ink flex items-center justify-center text-ink shrink-0 group-hover:scale-105 transition-transform">
              <MessageSquare size={14} className="stroke-[2.25]" />
            </div>
            <span className="text-sm tracking-tight select-none">
              <span className="font-bold">Finance</span>{" "}
              <span className="font-light text-ink-soft">Analyst</span>
            </span>
          </Link>

          {!isLoginPage && (
            <>
              {/* Desktop Nav Items */}
              <div className="hidden xl:flex items-center gap-1">
                {navItems.map((item) => {
                  const isActive =
                    pathname === item.href || (item.href === "/overview" && pathname === "/");
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      aria-current={isActive ? "page" : undefined}
                      className={`text-sm font-medium px-3 py-2 rounded-xl whitespace-nowrap transition-all duration-150 ${
                        isActive
                          ? "bg-lime text-ink font-semibold border border-ink/40 shadow-xs"
                          : "text-ink-soft hover:text-ink hover:bg-black/5"
                      }`}
                    >
                      {item.label}
                    </Link>
                  );
                })}
              </div>

              {/* Right Controls */}
              <div className="flex items-center gap-2">
                <HealthBadge />

                {/* Workspace Scope Chip */}
                {workspaceId && (
                  <Link
                    href="/settings#scope"
                    className="hidden sm:inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-surface-pure/80 border border-line text-[11px] font-mono font-medium text-ink hover:bg-canvas transition-colors max-w-[130px] truncate"
                    title="Demo scope, not authentication"
                  >
                    <span className="truncate">
                      {companyId ? (companyId.toLowerCase() === "microsoft" ? "MSFT" : companyId.toUpperCase()) : workspaceId}
                    </span>
                  </Link>
                )}

                {/* New Chat Button */}
                <button
                  onClick={handleNewChatClick}
                  className="inline-flex min-h-10 min-w-10 justify-center items-center gap-1.5 rounded-xl bg-lime text-ink border border-ink px-3 text-sm font-semibold shadow-xs hover:-translate-y-px transition-transform active:translate-y-0"
                  title="Start a new chat"
                >
                  <Plus size={13} strokeWidth={2.5} />
                  <span className="hidden sm:inline">New chat</span>
                </button>

                {/* Mobile Menu Button */}
                <button
                  onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
                  className="xl:hidden min-h-11 min-w-11 flex items-center justify-center rounded-xl hover:bg-black/5 text-ink"
                  aria-label="Toggle Navigation Menu"
                  aria-expanded={mobileMenuOpen}
                  aria-controls="mobile-navigation"
                >
                  {mobileMenuOpen ? <X size={18} /> : <Menu size={18} />}
                </button>
              </div>
            </>
          )}
        </nav>
      </header>

      {/* Mobile Drawer Sheet */}
      {mobileMenuOpen && !isLoginPage && (
        <div className="fixed inset-0 z-50 xl:hidden bg-black/30 backdrop-blur-xs flex flex-col justify-end p-4" onClick={() => setMobileMenuOpen(false)} onKeyDown={(event) => { if (event.key === "Escape") setMobileMenuOpen(false); }}>
          <div id="mobile-navigation" role="dialog" aria-label="Navigation menu" className="bg-surface rounded-3xl border border-line p-6 space-y-4 max-h-[85dvh] overflow-y-auto animate-in slide-in-from-bottom duration-150 shadow-2xl" onClick={(event) => event.stopPropagation()}>
            <div className="flex items-center justify-between pb-3 border-b border-line">
              <span className="text-sm font-bold text-ink">Navigation Menu</span>
              <button
                onClick={() => setMobileMenuOpen(false)}
                aria-label="Close navigation menu"
                className="min-h-11 min-w-11 flex items-center justify-center rounded-full hover:bg-black/5 text-ink-soft"
              >
                <X size={18} />
              </button>
            </div>

            <div className="flex flex-col gap-1.5">
              {navItems.map((item) => {
                const isActive = pathname === item.href;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={() => setMobileMenuOpen(false)}
                    className={`px-4 py-2.5 rounded-full text-xs font-medium ${
                      isActive
                        ? "bg-lime text-ink font-semibold border border-ink/40"
                        : "text-ink-soft hover:bg-black/5"
                    }`}
                  >
                    {item.label}
                  </Link>
                );
              })}
            </div>

            <div className="pt-3 border-t border-line flex items-center justify-between">
              <button
                onClick={() => {
                  setMobileMenuOpen(false);
                  setShowLeaveConfirm(true);
                }}
                className="flex items-center gap-1.5 text-xs font-medium text-rose-700 hover:text-rose-900"
              >
                <LogOut size={13} />
                <span>Leave workspace</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Confirmation Modals */}
      <Modal
        isOpen={showNewChatConfirm}
        onClose={() => setShowNewChatConfirm(false)}
        title="Cancel current response?"
        description="A research query is currently being processed. Do you want to cancel the active request and start a new chat?"
        confirmLabel="Cancel and start new"
        cancelLabel="Keep waiting"
        onConfirm={handleConfirmNewChat}
        isDestructive={true}
      />

      <Modal
        isOpen={showLeaveConfirm}
        onClose={() => setShowLeaveConfirm(false)}
        title="Leave workspace scope?"
        description="This clears your active workspace scope and all session-only chats, uploads, and calculations from this browser tab."
        confirmLabel="Leave workspace"
        cancelLabel="Stay"
        onConfirm={handleConfirmLeave}
        isDestructive={true}
      />
    </>
  );
}
