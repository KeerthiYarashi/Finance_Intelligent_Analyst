"use client";

import React, { useEffect } from "react";
import { X } from "lucide-react";
import { Button } from "./Button";

interface ModalProps {
  isOpen: boolean;
  onClose: () => void;
  title: string;
  description?: string;
  children?: React.ReactNode;
  confirmLabel?: string;
  cancelLabel?: string;
  onConfirm?: () => void;
  isDestructive?: boolean;
}

export function Modal({
  isOpen,
  onClose,
  title,
  description,
  children,
  confirmLabel = "Confirm",
  cancelLabel = "Cancel",
  onConfirm,
  isDestructive = false,
}: ModalProps) {
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    if (isOpen) {
      document.addEventListener("keydown", handleKeyDown);
      document.body.style.overflow = "hidden";
    }
    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      document.body.style.overflow = "unset";
    };
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-xs">
      <div
        className="bg-surface rounded-3xl border border-line shadow-xl max-w-md w-full p-6 space-y-4 relative animate-in fade-in zoom-in-95 duration-150"
        role="dialog"
        aria-modal="true"
      >
        <button
          onClick={onClose}
          className="absolute top-4 right-4 p-1.5 rounded-full hover:bg-black/5 text-ink-soft hover:text-ink transition-colors"
          aria-label="Close"
        >
          <X size={18} />
        </button>

        <div className="space-y-1 pr-6">
          <h3 className="text-base font-semibold text-ink">{title}</h3>
          {description && (
            <p className="text-xs text-ink-soft leading-relaxed">{description}</p>
          )}
        </div>

        {children && <div className="py-2 text-xs text-ink">{children}</div>}

        <div className="flex items-center justify-end gap-2.5 pt-3 border-t border-line">
          <Button variant="ghost" onClick={onClose} className="text-xs py-2 px-4 h-9">
            {cancelLabel}
          </Button>
          {onConfirm && (
            <Button
              variant={isDestructive ? "dark" : "primary-lime"}
              onClick={() => {
                onConfirm();
                onClose();
              }}
              className={`text-xs py-2 px-4 h-9 ${
                isDestructive ? "bg-rose-700 hover:bg-rose-800 border-rose-800" : ""
              }`}
            >
              {confirmLabel}
            </Button>
          )}
        </div>
      </div>
    </div>
  );
}
