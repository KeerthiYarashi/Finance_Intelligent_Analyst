"use client";

import React, { useState } from "react";
import { Drawer } from "@/components/ui/Drawer";
import { SourceCitation } from "@/lib/types";
import { CopyButton } from "@/components/ui/CopyButton";
import { FileText, ChevronUp, ChevronDown, ExternalLink, Search } from "lucide-react";

interface EvidenceDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  sources: SourceCitation[];
  initialActiveIndex?: number;
}

export function EvidenceDrawer({
  isOpen,
  onClose,
  sources,
  initialActiveIndex = 0,
}: EvidenceDrawerProps) {
  const [activeIndex, setActiveIndex] = useState(initialActiveIndex);
  const [filterQuery, setFilterQuery] = useState("");

  const filteredSources = sources.filter((s) => {
    if (!filterQuery.trim()) return true;
    const q = filterQuery.toLowerCase();
    return (
      s.source_filename.toLowerCase().includes(q) ||
      (s.section && s.section.toLowerCase().includes(q)) ||
      (s.excerpt && s.excerpt.toLowerCase().includes(q))
    );
  });

  const currentSource = filteredSources[activeIndex] || filteredSources[0];

  const handlePrev = () => {
    if (activeIndex > 0) setActiveIndex(activeIndex - 1);
  };

  const handleNext = () => {
    if (activeIndex < filteredSources.length - 1) setActiveIndex(activeIndex + 1);
  };

  return (
    <Drawer
      isOpen={isOpen}
      onClose={onClose}
      title={`Evidence (${sources.length})`}
      subtitle="Retrieved excerpts and attested source filings"
    >
      {sources.length === 0 ? (
        <div className="text-center py-12 text-xs text-ink-soft">
          No source references were returned for this response.
        </div>
      ) : (
        <div className="space-y-4">
          {/* Filter if N > 6 */}
          {sources.length > 6 && (
            <div className="relative">
              <Search size={14} className="absolute left-3 top-2.5 text-ink-soft" />
              <input
                type="text"
                placeholder="Filter sources by name, section..."
                value={filterQuery}
                onChange={(e) => {
                  setFilterQuery(e.target.value);
                  setActiveIndex(0);
                }}
                className="w-full pl-8 pr-3 py-1.5 rounded-full bg-surface-pure border border-line text-xs text-ink placeholder:text-ink-soft focus:outline-none focus:ring-1 focus:ring-ink"
              />
            </div>
          )}

          {/* Navigation Controls */}
          {filteredSources.length > 1 && (
            <div className="flex items-center justify-between pb-2 border-b border-line text-xs">
              <span className="text-ink-soft font-mono">
                Item {activeIndex + 1} of {filteredSources.length}
              </span>
              <div className="flex items-center gap-1">
                <button
                  onClick={handlePrev}
                  disabled={activeIndex === 0}
                  className="p-1 rounded-full hover:bg-black/5 disabled:opacity-30 text-ink"
                  title="Previous source"
                >
                  <ChevronUp size={16} />
                </button>
                <button
                  onClick={handleNext}
                  disabled={activeIndex === filteredSources.length - 1}
                  className="p-1 rounded-full hover:bg-black/5 disabled:opacity-30 text-ink"
                  title="Next source"
                >
                  <ChevronDown size={16} />
                </button>
              </div>
            </div>
          )}

          {/* Active Item Card */}
          {currentSource && (
            <div className="bg-surface-pure rounded-2xl border border-line p-4 space-y-3 shadow-xs">
              <div className="flex items-start justify-between gap-2">
                <div className="space-y-0.5">
                  <div className="flex items-center gap-1.5 text-xs font-bold text-ink">
                    <FileText size={14} className="text-ink-soft" />
                    <span className="break-all">{currentSource.source_filename}</span>
                  </div>
                  <div className="flex items-center gap-2 text-[11px] text-ink-soft">
                    {currentSource.page !== null && currentSource.page !== undefined && (
                      <span className="font-mono">Page {currentSource.page}</span>
                    )}
                    {currentSource.section && (
                      <span className="truncate max-w-[200px]">· {currentSource.section}</span>
                    )}
                    {currentSource.rank && (
                      <span className="font-mono">· Rank #{currentSource.rank}</span>
                    )}
                  </div>
                </div>

                {/* Disabled Open PDF Button with Honest Tooltip */}
                <button
                  disabled
                  title="No document viewer endpoint available"
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-canvas text-ink-soft text-[10px] font-medium border border-line cursor-not-allowed opacity-60"
                >
                  <ExternalLink size={11} />
                  <span>Open</span>
                </button>
              </div>

              {/* Excerpt Quote Block */}
              {currentSource.excerpt ? (
                <div className="p-3 bg-canvas/60 rounded-xl border-l-2 border-ink text-xs text-ink leading-relaxed whitespace-pre-wrap font-sans">
                  &ldquo;{currentSource.excerpt}&rdquo;
                </div>
              ) : (
                <div className="text-xs text-ink-soft italic">
                  Evidence reference: {currentSource.evidence_id}
                </div>
              )}

              {/* Action Buttons */}
              <div className="flex items-center justify-between pt-2 border-t border-line text-xs">
                {currentSource.excerpt ? (
                  <CopyButton
                    text={currentSource.excerpt}
                    label="Copy excerpt"
                    copiedLabel="Excerpt copied"
                  />
                ) : <span />}

                <CopyButton
                  text={`${currentSource.source_filename}${
                    currentSource.page ? `, Page ${currentSource.page}` : ""
                  } (Evidence ID: ${currentSource.evidence_id})`}
                  label="Copy citation"
                  copiedLabel="Citation copied"
                />
              </div>
            </div>
          )}

          {/* Quick Item List Pills */}
          <div className="space-y-1.5 pt-2">
            <h4 className="text-[11px] font-semibold text-ink uppercase tracking-wider">
              All Cited Documents
            </h4>
            <div className="flex flex-col gap-1.5">
              {filteredSources.map((s, idx) => (
                <button
                  key={idx}
                  onClick={() => setActiveIndex(idx)}
                  className={`w-full text-left p-2.5 rounded-xl border text-xs transition-colors flex items-center justify-between ${
                    idx === activeIndex
                      ? "bg-lime-tint border-ink font-medium"
                      : "bg-surface-pure border-line hover:border-ink-soft/40"
                  }`}
                >
                  <span className="truncate pr-2">{s.source_filename}</span>
                  <span className="text-[10px] font-mono text-ink-soft shrink-0">
                    {s.page ? `p.${s.page}` : s.evidence_type}
                  </span>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </Drawer>
  );
}
