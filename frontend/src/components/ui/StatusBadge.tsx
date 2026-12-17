"use client";

import React from "react";

interface StatusBadgeProps {
  status?: "connected" | "checking" | "unavailable" | "ready" | "not_ready" | "pass" | "fail" | "uncertain" | "not_applicable" | "neutral";
  label: string;
  dotColor?: string;
  onClick?: () => void;
  className?: string;
  title?: string;
}

export function StatusBadge({
  status,
  label,
  dotColor,
  onClick,
  className = "",
  title,
}: StatusBadgeProps) {
  const getDotClass = () => {
    if (dotColor) return dotColor;
    switch (status) {
      case "connected":
      case "ready":
      case "pass":
        return "bg-emerald-600";
      case "fail":
      case "unavailable":
        return "bg-error";
      case "uncertain":
      case "checking":
        return "bg-warning";
      case "not_applicable":
      case "neutral":
      default:
        return "bg-ink-soft";
    }
  };

  const Component = onClick ? "button" : "div";

  return (
    <Component
      onClick={onClick}
      title={title}
      className={`inline-flex items-center gap-1.5 rounded-full bg-surface-pure border border-line px-3 py-1 text-xs font-medium text-ink transition-colors ${
        onClick ? "hover:bg-canvas cursor-pointer" : ""
      } ${className}`}
    >
      <span className={`w-2 h-2 rounded-full ${getDotClass()} shrink-0`} />
      <span>{label}</span>
    </Component>
  );
}

export function MicroTag({
  children,
  className = "",
  variant = "lime",
}: {
  children: React.ReactNode;
  className?: string;
  variant?: "lime" | "pink" | "neutral" | "success" | "warning" | "error";
}) {
  const variantStyles = {
    lime: "bg-lime text-ink border border-ink/20",
    pink: "bg-pink text-ink border border-line",
    neutral: "bg-canvas text-ink-soft border border-line",
    success: "bg-emerald-50 text-emerald-800 border border-emerald-200",
    warning: "bg-amber-50 text-amber-800 border border-amber-200",
    error: "bg-rose-50 text-rose-800 border border-rose-200",
  };

  return (
    <span
      className={`inline-flex items-center uppercase text-[10px] font-semibold tracking-wider px-2 py-0.5 rounded-full select-none ${variantStyles[variant]} ${className}`}
    >
      {children}
    </span>
  );
}

export function IconChip({
  icon,
  className = "",
}: {
  icon: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={`w-8 h-8 rounded-full bg-pink border border-line flex items-center justify-center text-ink shrink-0 ${className}`}
    >
      {icon}
    </div>
  );
}

export function KeyHint({ children }: { children: React.ReactNode }) {
  return (
    <kbd className="inline-block px-1.5 py-0.5 text-[10px] font-mono text-ink-soft bg-canvas rounded border border-line shadow-xs">
      {children}
    </kbd>
  );
}
