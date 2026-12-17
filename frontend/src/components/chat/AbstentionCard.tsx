"use client";

import React from "react";
import Link from "next/link";
import { ShieldAlert, ArrowUpRight, UploadCloud, FileText } from "lucide-react";
import { Button } from "@/components/ui/Button";

interface AbstentionCardProps {
  reason?: string | null;
  onNarrowQuery?: () => void;
  onOpenSources?: () => void;
  hasSources?: boolean;
}

export function AbstentionCard({
  reason,
  onNarrowQuery,
  onOpenSources,
  hasSources = false,
}: AbstentionCardProps) {
  const explanation =
    reason ||
    "Authoritative SEC filing evidence was insufficient to verify or ground an accurate response for this specific query without speculation.";

  return (
    <div className="p-4 sm:p-5 rounded-2xl bg-amber-50/80 border border-amber-300 text-ink space-y-3 shadow-xs">
      <div className="flex items-start gap-3">
        <ShieldAlert className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" />
        <div className="space-y-1">
          <h4 className="text-xs font-bold uppercase tracking-wider text-amber-900">
            Insufficient Evidence
          </h4>
          <p className="text-xs text-amber-950 leading-relaxed font-sans">
            {explanation}
          </p>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-amber-200/60 text-xs">
        {onNarrowQuery && (
          <Button
            variant="outline"
            onClick={onNarrowQuery}
            className="text-xs py-1.5 px-3 h-8 bg-surface-pure border-amber-300 text-amber-950 hover:bg-amber-100/60"
            icon={<ArrowUpRight size={12} />}
          >
            Ask a narrower question
          </Button>
        )}

        <Link href="/documents">
          <Button
            variant="ghost"
            className="text-xs py-1.5 px-3 h-8 text-amber-900 hover:bg-amber-100/60"
            icon={<UploadCloud size={12} />}
          >
            Upload a source document
          </Button>
        </Link>

        {hasSources && onOpenSources && (
          <Button
            variant="ghost"
            onClick={onOpenSources}
            className="text-xs py-1.5 px-3 h-8 text-amber-900 hover:bg-amber-100/60"
            icon={<FileText size={12} />}
          >
            View sources considered
          </Button>
        )}
      </div>
    </div>
  );
}
