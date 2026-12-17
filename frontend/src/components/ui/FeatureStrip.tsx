"use client";

import React from "react";
import { FileSearch, Calculator, ShieldCheck } from "lucide-react";
import { IconChip } from "./StatusBadge";

export function FeatureStrip() {
  const features = [
    {
      icon: <FileSearch size={16} strokeWidth={1.75} />,
      title: "Evidence-grounded",
      desc: "Answers link directly to retrieved sources.",
    },
    {
      icon: <Calculator size={16} strokeWidth={1.75} />,
      title: "Calculation details",
      desc: "Returned results are shown with verified inputs.",
    },
    {
      icon: <ShieldCheck size={16} strokeWidth={1.75} />,
      title: "Validation & abstention",
      desc: "The system states when evidence is insufficient.",
    },
  ];

  return (
    <div className="w-full max-w-3xl mx-auto bg-surface rounded-3xl border border-line shadow-xs overflow-hidden">
      <div className="grid grid-cols-1 md:grid-cols-3 divide-y md:divide-y-0 md:divide-x divide-line">
        {features.map((f, i) => (
          <div key={i} className="p-5 flex items-start gap-3.5">
            <IconChip icon={f.icon} />
            <div className="space-y-0.5">
              <h4 className="text-xs font-semibold text-ink">{f.title}</h4>
              <p className="text-xs text-ink-soft leading-relaxed">{f.desc}</p>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
