"use client";

import React from "react";

export function Skeleton({ className = "" }: { className?: string }) {
  return (
    <div
      className={`animate-pulse bg-gradient-to-r from-canvas via-pink/20 to-canvas rounded-xl ${className}`}
    />
  );
}

export function AssistantSkeleton() {
  return (
    <div className="bg-surface rounded-3xl border border-line p-6 space-y-4 max-w-3xl w-full">
      <div className="flex items-center gap-3">
        <div className="w-8 h-8 rounded-full bg-pink/40 animate-pulse" />
        <Skeleton className="h-4 w-32" />
      </div>
      <div className="space-y-2.5 pt-2">
        <Skeleton className="h-4 w-5/6" />
        <Skeleton className="h-4 w-4/6" />
        <Skeleton className="h-4 w-3/4" />
      </div>
      <div className="pt-2 flex items-center justify-between text-xs text-ink-soft">
        <span>Researching your documents…</span>
      </div>
    </div>
  );
}

export function EmptyState({
  icon,
  title,
  description,
  action,
}: {
  icon?: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="bg-surface rounded-3xl border border-line p-8 text-center flex flex-col items-center justify-center space-y-3 max-w-md mx-auto my-6">
      {icon && (
        <div className="w-12 h-12 rounded-full bg-canvas flex items-center justify-center text-ink-soft mb-1">
          {icon}
        </div>
      )}
      <h3 className="text-base font-semibold text-ink">{title}</h3>
      <p className="text-xs text-ink-soft leading-relaxed max-w-sm">{description}</p>
      {action && <div className="pt-2">{action}</div>}
    </div>
  );
}
