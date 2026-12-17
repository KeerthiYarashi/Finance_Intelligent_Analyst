"use client";

import React, { useState } from "react";
import { Calculator, ChevronDown, ChevronUp } from "lucide-react";
import { MicroTag } from "@/components/ui/StatusBadge";
import { CopyButton } from "@/components/ui/CopyButton";

interface CalculationData {
  operation?: string;
  inputs?: Record<string, any>;
  result?: any;
  formula?: string;
  steps?: string[];
  unit?: string;
}

interface CalculationCardProps {
  calculation: CalculationData;
  className?: string;
}

export function CalculationCard({ calculation, className = "" }: CalculationCardProps) {
  const [showArithmetic, setShowArithmetic] = useState(false);

  if (!calculation || (calculation.result === undefined && !calculation.operation)) {
    return null;
  }

  const operationName = calculation.operation || "Quantitative Calculation";
  const resultDisplay =
    typeof calculation.result === "number"
      ? calculation.result.toLocaleString(undefined, { maximumFractionDigits: 6 })
      : String(calculation.result ?? "N/A");

  return (
    <div
      className={`bg-surface-pure rounded-2xl border border-line p-4 space-y-3 shadow-xs border-l-4 border-l-emerald-600 ${className}`}
    >
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <div className="w-6 h-6 rounded-full bg-pink flex items-center justify-center text-ink shrink-0">
            <Calculator size={13} strokeWidth={2} />
          </div>
          <span className="text-xs font-bold text-ink uppercase tracking-wider">
            {operationName}
          </span>
        </div>
        <MicroTag variant="lime">Computed result</MicroTag>
      </div>

      {/* Input Breakdown */}
      {calculation.inputs && Object.keys(calculation.inputs).length > 0 && (
        <div className="space-y-1.5 pt-1 text-xs">
          <div className="text-[10px] font-semibold text-ink-soft uppercase tracking-wider">
            Verified Inputs
          </div>
          <div className="bg-canvas/50 rounded-xl p-2.5 space-y-1">
            {Object.entries(calculation.inputs).map(([key, val]) => (
              <div key={key} className="flex items-center justify-between font-mono text-[11px]">
                <span className="text-ink-soft">{key.replace(/_/g, " ")}:</span>
                <span className="text-ink font-semibold tabular-nums">{String(val)}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Formula / Steps Expander if returned */}
      {(calculation.formula || (calculation.steps && calculation.steps.length > 0)) && (
        <div className="pt-1">
          <button
            onClick={() => setShowArithmetic(!showArithmetic)}
            className="flex items-center gap-1 text-[11px] font-medium text-ink-soft hover:text-ink transition-colors"
          >
            <span>View arithmetic steps</span>
            {showArithmetic ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
          </button>

          {showArithmetic && (
            <div className="mt-2 p-2.5 rounded-xl bg-canvas text-[11px] font-mono space-y-1 border border-line">
              {calculation.formula && (
                <div>
                  <span className="text-ink-soft">Formula: </span>
                  <span className="text-ink font-semibold">{calculation.formula}</span>
                </div>
              )}
              {calculation.steps && calculation.steps.map((st, i) => (
                <div key={i} className="text-ink-soft">
                  Step {i + 1}: {st}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Result Row */}
      <div className="pt-2 border-t border-line flex items-center justify-between">
        <div>
          <div className="text-[10px] text-ink-soft uppercase tracking-wider font-semibold">
            Final Computed Result
          </div>
          <div className="text-base sm:text-lg font-bold font-mono text-ink tabular-nums">
            {resultDisplay} {calculation.unit ? calculation.unit : ""}
          </div>
        </div>

        <CopyButton
          text={`${resultDisplay} (${operationName})`}
          label="Copy result"
          copiedLabel="Copied"
        />
      </div>
    </div>
  );
}
