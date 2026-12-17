"use client";

import React, { useState } from "react";
import { AlertCircle, Copy, Check, RotateCw } from "lucide-react";
import { Button } from "./Button";

export function ErrorCard({
  title = "Can't reach the backend",
  message,
  recoveryHint,
  onRetry,
  onCheckStatus,
  onDismiss,
}: {
  title?: string;
  message: string;
  recoveryHint?: string;
  onRetry?: () => void;
  onCheckStatus?: () => void;
  onDismiss?: () => void;
}) {
  return (
    <div className="bg-rose-50/70 border border-rose-200 text-rose-950 rounded-3xl p-5 space-y-3 max-w-3xl w-full">
      <div className="flex items-start gap-3">
        <AlertCircle className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
        <div className="flex-1 space-y-1">
          <h4 className="text-sm font-semibold text-rose-900">{title}</h4>
          <p className="text-xs text-rose-800 leading-relaxed">{message}</p>
          {recoveryHint && (
            <p className="text-[11px] text-rose-700 italic pt-1">{recoveryHint}</p>
          )}
        </div>
      </div>
      <div className="flex items-center gap-2 pt-2 border-t border-rose-200/60 text-xs">
        {onRetry && (
          <Button
            variant="outline"
            onClick={onRetry}
            className="text-xs py-1.5 px-3 h-8 bg-white border-rose-300 text-rose-900 hover:bg-rose-100/50"
            icon={<RotateCw size={12} />}
          >
            Retry
          </Button>
        )}
        {onCheckStatus && (
          <Button
            variant="ghost"
            onClick={onCheckStatus}
            className="text-xs py-1.5 px-3 h-8 text-rose-900 hover:bg-rose-100/50"
          >
            Check backend status
          </Button>
        )}
        {onDismiss && (
          <Button
            variant="ghost"
            onClick={onDismiss}
            className="text-xs py-1.5 px-3 h-8 text-rose-700 hover:bg-rose-100/50 ml-auto"
          >
            Dismiss
          </Button>
        )}
      </div>
    </div>
  );
}

export function CopyButton({
  text,
  label = "Copy",
  copiedLabel = "Copied",
  className = "",
}: {
  text: string;
  label?: string;
  copiedLabel?: string;
  className?: string;
}) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch (e) {
      console.error("Clipboard copy failed", e);
    }
  };

  return (
    <button
      onClick={handleCopy}
      className={`inline-flex items-center gap-1.5 text-xs text-ink-soft hover:text-ink transition-colors font-medium ${className}`}
      title={label}
    >
      {copied ? (
        <>
          <Check size={13} className="text-emerald-600" />
          <span className="text-emerald-700">{copiedLabel}</span>
        </>
      ) : (
        <>
          <Copy size={13} />
          <span>{label}</span>
        </>
      )}
    </button>
  );
}
