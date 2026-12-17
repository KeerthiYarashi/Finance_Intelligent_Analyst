"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useChat } from "@/components/ChatContext";
import { Calculator, Search, ArrowUpRight, ArrowUpDown, Trash2, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { MicroTag } from "@/components/ui/StatusBadge";
import { CalculationCard } from "@/components/chat/CalculationCard";
import { EmptyState } from "@/components/ui/Skeleton";
import { Modal } from "@/components/ui/Modal";

export default function CalculationsPage() {
  const { calculations } = useChat();

  const [searchQuery, setSearchQuery] = useState("");
  const [sortOrder, setSortOrder] = useState<"newest" | "oldest">("newest");
  const [showClearConfirm, setShowClearConfirm] = useState(false);
  const [sessionCalcs, setSessionCalcs] = useState(calculations);

  // Sync if new calculations arrive
  React.useEffect(() => {
    setSessionCalcs(calculations);
  }, [calculations]);

  const filteredCalcs = sessionCalcs
    .filter((item) => {
      if (!searchQuery.trim()) return true;
      const q = searchQuery.toLowerCase();
      const op = (item.calc.operation || "").toLowerCase();
      const question = item.question.toLowerCase();
      return op.includes(q) || question.includes(q);
    })
    .sort((a, b) => {
      const timeA = Number(a.id) || 0;
      const timeB = Number(b.id) || 0;
      return sortOrder === "newest" ? timeB - timeA : timeA - timeB;
    });

  const handleClear = () => {
    setSessionCalcs([]);
  };

  return (
    <div className="space-y-8 w-full min-w-0">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <h1 className="text-3xl sm:text-4xl font-light tracking-tight text-ink">
              Calculations
            </h1>
            <MicroTag variant="lime">Session ledger</MicroTag>
          </div>
          <p className="text-xs sm:text-sm text-ink-soft leading-relaxed max-w-xl">
            Calculation results returned during this browser session. Values are deterministic and never recomputed client-side.
          </p>
        </div>

        {sessionCalcs.length > 0 && (
          <Button
            variant="outline"
            onClick={() => setShowClearConfirm(true)}
            className="text-xs py-1.5 px-3.5 h-9 self-start sm:self-auto border-rose-200 text-rose-800 hover:bg-rose-50"
            icon={<Trash2 size={13} />}
          >
            Clear session calculations
          </Button>
        )}
      </div>

      {sessionCalcs.length === 0 ? (
        <EmptyState
          icon={<Calculator size={24} />}
          title="No calculations returned yet"
          description="Ask a question that needs a calculation, such as the percentage change between two reported values in filings."
          action={
            <Link href="/ask">
              <Button variant="primary-lime" className="text-xs py-2 px-4" icon={<Sparkles size={13} />}>
                Ask Finance AI
              </Button>
            </Link>
          }
        />
      ) : (
        <div className="space-y-6">
          {/* Controls Bar */}
          <div className="flex flex-col sm:flex-row gap-3 items-center justify-between">
            <div className="relative w-full sm:w-72">
              <Search size={14} className="absolute left-3 top-2.5 text-ink-soft" />
              <input
                type="text"
                placeholder="Filter calculations by operation or query…"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full pl-8 pr-3 py-1.5 rounded-full bg-surface border border-line text-xs text-ink placeholder:text-ink-soft focus:outline-none focus:ring-1 focus:ring-ink"
              />
            </div>

            <button
              onClick={() => setSortOrder(sortOrder === "newest" ? "oldest" : "newest")}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-surface border border-line text-xs font-medium text-ink hover:bg-canvas transition-colors self-end sm:self-auto"
            >
              <ArrowUpDown size={12} />
              <span>{sortOrder === "newest" ? "Newest first" : "Oldest first"}</span>
            </button>
          </div>

          {/* List of Calculation Cards */}
          <div className="space-y-5">
            {filteredCalcs.map((item) => (
              <Card key={item.id} className="p-6 space-y-4 bg-surface border-line">
                <div className="flex items-start justify-between gap-4 pb-3 border-b border-line">
                  <div className="space-y-1">
                    <span className="text-[10px] font-semibold text-ink-soft uppercase tracking-wider">
                      Originating Query
                    </span>
                    <h3 className="text-xs sm:text-sm font-semibold text-ink italic leading-snug">
                      &ldquo;{item.question}&rdquo;
                    </h3>
                  </div>

                  <Link href="/ask">
                    <Button
                      variant="outline"
                      className="text-xs py-1 px-3 h-8 shrink-0 bg-surface-pure"
                      icon={<ArrowUpRight size={12} />}
                    >
                      Go to message
                    </Button>
                  </Link>
                </div>

                <CalculationCard calculation={item.calc} />
              </Card>
            ))}
          </div>
        </div>
      )}

      {/* Clear Confirmation Modal */}
      <Modal
        isOpen={showClearConfirm}
        onClose={() => setShowClearConfirm(false)}
        title="Clear session calculations?"
        description="This removes all calculation cards collected in this browser tab. No calculations API is called or altered on the server."
        confirmLabel="Clear calculations"
        cancelLabel="Keep"
        onConfirm={handleClear}
        isDestructive={true}
      />
    </div>
  );
}
