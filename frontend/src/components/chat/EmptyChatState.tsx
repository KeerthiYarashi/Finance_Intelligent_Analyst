"use client";

import React from "react";
import { FileText, BarChart3, ShieldCheck, Calculator, ArrowUpRight } from "lucide-react";
import { MicroTag } from "@/components/ui/StatusBadge";

interface EmptyChatStateProps {
  onSelectPrompt: (prompt: string) => void;
}

export function EmptyChatState({ onSelectPrompt }: EmptyChatStateProps) {
  const suggestedPrompts = [
    {
      title: "Summarize a report",
      query: "Summarize the primary revenue drivers and segment performance from the latest report.",
      icon: <FileText size={16} strokeWidth={1.75} />,
    },
    {
      title: "Compare periods",
      query: "Compare Microsoft revenue and cloud growth between FY26 Q1 and FY26 Q2.",
      icon: <BarChart3 size={16} strokeWidth={1.75} />,
    },
    {
      title: "Verify a figure",
      query: "Verify operating margin and segment growth disclosures in the latest 10-Q filing.",
      icon: <ShieldCheck size={16} strokeWidth={1.75} />,
    },
    {
      title: "Calculate a change",
      query: "Calculate the percentage change in cloud revenue from Q1 to Q2 based on reported figures.",
      icon: <Calculator size={16} strokeWidth={1.75} />,
    },
  ];

  return (
    <div className="py-12 sm:py-16 flex flex-col items-center justify-center text-center space-y-8 max-w-2xl mx-auto px-4">
      {/* Abstract Finance SVG (original lime/pink/ink) */}
      <div className="w-20 h-20 relative flex items-center justify-center">
        <svg
          viewBox="0 0 100 100"
          className="w-full h-full"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
        >
          {/* Pink pill background */}
          <rect x="15" y="25" width="55" height="55" rx="18" fill="#F9D4E0" stroke="#111111" strokeWidth="2.5" />
          {/* Lime overlapping pill */}
          <rect x="35" y="15" width="50" height="50" rx="16" fill="#C8FF00" stroke="#111111" strokeWidth="2.5" />
          {/* Geometric chart lines */}
          <path d="M45 48L55 38L65 44L75 32" stroke="#111111" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
          <circle cx="75" cy="32" r="3" fill="#111111" />
        </svg>
      </div>

      <div className="space-y-3">
        <div className="flex justify-center">
          <MicroTag variant="lime">Evidence-grounded research</MicroTag>
        </div>
        <h1 className="text-3xl sm:text-5xl font-light tracking-tight text-ink">
          Ask <span className="font-bold text-ink">Finance</span> AI
        </h1>
        <p className="text-xs sm:text-sm text-ink-soft max-w-md mx-auto leading-relaxed">
          Answers are strictly grounded in documents available to your active workspace scope.
        </p>
      </div>

      {/* 4 Suggested Prompt Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 w-full text-left pt-2">
        {suggestedPrompts.map((item, idx) => (
          <button
            key={idx}
            onClick={() => onSelectPrompt(item.query)}
            className="p-4 rounded-3xl bg-surface border border-line hover:border-ink hover:shadow-xs transition-all duration-150 flex flex-col justify-between group space-y-2.5 text-left"
          >
            <div className="flex items-center justify-between w-full">
              <div className="flex items-center gap-2 text-xs font-semibold text-ink">
                <span className="w-7 h-7 rounded-full bg-pink border border-line flex items-center justify-center text-ink shrink-0 group-hover:scale-105 transition-transform">
                  {item.icon}
                </span>
                <span>{item.title}</span>
              </div>
              <ArrowUpRight
                size={14}
                className="text-ink-soft group-hover:text-ink transition-colors shrink-0"
              />
            </div>
            <p className="text-[11px] text-ink-soft leading-relaxed line-clamp-2">
              {item.query}
            </p>
          </button>
        ))}
      </div>
    </div>
  );
}
