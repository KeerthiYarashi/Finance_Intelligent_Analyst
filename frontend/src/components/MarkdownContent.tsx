"use client";

import React from "react";

interface MarkdownContentProps {
  content: string;
  isStreaming?: boolean;
  statusText?: string;
}

export const MarkdownContent = React.memo(function MarkdownContent({ content, isStreaming, statusText }: MarkdownContentProps) {
  // If no content yet and streaming, show ChatGPT-style thinking pulse
  if (!content.trim() && isStreaming) {
    return (
      <div className="flex items-center gap-2.5 py-1 text-ink-soft text-xs font-medium">
        <span className="flex items-center gap-1">
          <span className="w-2 h-2 rounded-full bg-lime border border-ink animate-bounce" style={{ animationDelay: "0ms" }} />
          <span className="w-2 h-2 rounded-full bg-lime border border-ink animate-bounce" style={{ animationDelay: "150ms" }} />
          <span className="w-2 h-2 rounded-full bg-lime border border-ink animate-bounce" style={{ animationDelay: "300ms" }} />
        </span>
        <span className="text-ink-soft font-mono">{statusText || "Preparing your answer…"}</span>
      </div>
    );
  }

  // Parse lines and group them into blocks (paragraphs, lists, headers)
  const lines = content.split("\n");
  const elements: React.ReactNode[] = [];

  let currentList: { indent: number; text: string; isOrdered: boolean; num?: string }[] = [];

  const flushList = (keyPrefix: string, isLastBlock: boolean = false) => {
    if (currentList.length === 0) return;
    const listItems = [...currentList];
    currentList = [];

    elements.push(
      <ul key={`${keyPrefix}-list`} className="my-2.5 space-y-1.5 text-sm leading-relaxed">
        {listItems.map((item, idx) => {
          const isFinalItem = isLastBlock && idx === listItems.length - 1;
          return (
            <li
              key={idx}
              className={`flex items-start gap-2.5 ${item.indent > 0 ? "ml-5" : ""}`}
            >
              {item.isOrdered ? (
                <span className="font-bold font-mono text-[11px] px-1.5 py-0.5 bg-canvas text-ink rounded border border-line shrink-0 mt-0.5">
                  {item.num}
                </span>
              ) : (
                <span className="w-1.5 h-1.5 rounded-full bg-ink shrink-0 mt-2" />
              )}
              <span className="flex-1 text-ink">
                {renderInline(formatMathText(item.text))}
                {isFinalItem && isStreaming && (
                  <span className="inline-block w-1.5 h-4 ml-1 bg-ink animate-pulse align-middle" />
                )}
              </span>
            </li>
          );
        })}
      </ul>
    );
  };

  const totalLines = lines.length;
  let tableEnd = -1;
  const cells = (line: string) => line.trim().replace(/^\|/, "").replace(/\|$/, "").split(/(?<!\\)\|/).map((cell) => cell.trim().replace(/\\\|/g, "|"));

  lines.forEach((line, index) => {
    if (index <= tableEnd) return;
    const trimmed = line.trim();
    const isLastLine = index === totalLines - 1;

    const separators = index + 1 < totalLines ? cells(lines[index + 1]) : [];
    if (trimmed.includes('|') && separators.length > 1 && separators.every((cell) => /^:?-{3,}:?$/.test(cell))) {
      flushList(`table-${index}`);
      const headers = cells(line);
      const rows: string[][] = [];
      let end = index + 2;
      while (end < totalLines && lines[end].trim() && lines[end].includes('|')) {
        rows.push(cells(lines[end]));
        end++;
      }
      tableEnd = end - 1;
      elements.push(
        <div key={`table-${index}`} className="my-4 max-w-full overflow-x-auto rounded-xl border border-line">
          <table className="w-full text-left text-sm">
            <thead className="bg-canvas"><tr>{headers.map((header, column) => (
              <th key={column} scope="col" className="px-4 py-3 font-semibold whitespace-nowrap">{renderInline(header)}</th>
            ))}</tr></thead>
            <tbody>{rows.map((row, rowIndex) => <tr key={rowIndex} className="border-t border-line">{headers.map((_, column) => (
              <td key={column} className="px-4 py-3 align-top">{renderInline(row[column] || '')}</td>
            ))}</tr>)}</tbody>
          </table>
        </div>
      );
      return;
    }

    // Empty line flushes active lists
    if (!trimmed) {
      flushList(`line-${index}`, false);
      return;
    }

    // Check for headers (###, ##, #)
    if (trimmed.startsWith("### ")) {
      flushList(`h3-${index}`, false);
      elements.push(
        <h4 key={`h3-${index}`} className="text-sm font-bold text-ink mt-4 mb-2 flex items-center gap-2">
          <span className="w-1.5 h-3.5 rounded-full bg-lime border border-ink inline-block" />
          <span>{renderInline(trimmed.replace(/^###\s+/, ""))}</span>
          {isLastLine && isStreaming && (
            <span className="inline-block w-1.5 h-3.5 ml-1 bg-ink animate-pulse align-middle" />
          )}
        </h4>
      );
      return;
    }

    if (trimmed.startsWith("## ")) {
      flushList(`h2-${index}`, false);
      elements.push(
        <h3 key={`h2-${index}`} className="text-base font-bold text-ink mt-5 mb-2 pb-1 border-b border-line">
          {renderInline(trimmed.replace(/^##\s+/, ""))}
          {isLastLine && isStreaming && (
            <span className="inline-block w-1.5 h-4 ml-1 bg-ink animate-pulse align-middle" />
          )}
        </h3>
      );
      return;
    }

    if (trimmed.startsWith("# ")) {
      flushList(`h1-${index}`, false);
      elements.push(
        <h2 key={`h1-${index}`} className="text-lg font-bold text-ink mt-6 mb-3">
          {renderInline(trimmed.replace(/^#\s+/, ""))}
          {isLastLine && isStreaming && (
            <span className="inline-block w-1.5 h-4 ml-1 bg-ink animate-pulse align-middle" />
          )}
        </h2>
      );
      return;
    }

    // Check for unordered lists (*, -, +)
    const bulletMatch = line.match(/^(\s*)([*+-])\s+(.+)$/);
    if (bulletMatch) {
      const indent = Math.floor(bulletMatch[1].length / 2);
      const text = bulletMatch[3];
      currentList.push({ indent, text, isOrdered: false });
      return;
    }

    // Check for ordered lists (1. 2.)
    const orderedMatch = line.match(/^(\s*)(\d+\.)\s+(.+)$/);
    if (orderedMatch) {
      const indent = Math.floor(orderedMatch[1].length / 2);
      const num = orderedMatch[2];
      const text = orderedMatch[3];
      currentList.push({ indent, text, isOrdered: true, num });
      return;
    }

    // Styled block formula for $$ ... $$ or \[ ... \]
    if ((trimmed.startsWith("$$") && trimmed.endsWith("$$") && trimmed.length > 4) ||
        (trimmed.startsWith("\\[") && trimmed.endsWith("\\]") && trimmed.length > 4)) {
      flushList(`formula-${index}`, false);
      const inner = formatMathText(trimmed.slice(2, -2).trim());
      elements.push(
        <div
          key={`formula-${index}`}
          className="my-2.5 px-3.5 py-2.5 rounded-xl bg-canvas border border-line font-mono text-xs sm:text-sm text-ink overflow-x-auto"
        >
          {inner}
        </div>
      );
      return;
    }

    // Regular paragraph line
    flushList(`p-${index}`, false);
    elements.push(
      <p key={`p-${index}`} className="my-2 text-sm leading-relaxed text-ink">
        {renderInline(formatMathText(trimmed))}
        {isLastLine && isStreaming && (
          <span className="inline-block w-1.5 h-4 ml-1 bg-ink animate-pulse align-middle" />
        )}
      </p>
    );
  });

  flushList("end", true);

  return <div className="space-y-1 font-sans">{elements}</div>;
});

function formatMathText(text: string): string {
  if (!text.includes("\\") && !text.includes("$$")) return text;
  let out = text
    .replace(/\$\$([\s\S]*?)\$\$/g, (_, inner) => inner.trim())
    .replace(/\\\[([\s\S]*?)\\\]/g, (_, inner) => inner.trim())
    .replace(/\\\(([\s\S]*?)\\\)/g, (_, inner) => inner.trim())
    .replace(/\\text\{([^{}]*)\}/g, "$1")
    .replace(/\\mathrm\{([^{}]*)\}/g, "$1")
    .replace(/\\textbf\{([^{}]*)\}/g, "$1");

  // Convert nested/simple \frac{a}{b} -> (a) / (b)
  for (let i = 0; i < 3; i++) {
    out = out.replace(/\\frac\{([^{}]+)\}\{([^{}]+)\}/g, "($1) / ($2)");
  }

  out = out
    .replace(/\\left\(/g, "(")
    .replace(/\\right\)/g, ")")
    .replace(/\\left\[/g, "[")
    .replace(/\\right\]/g, "]")
    .replace(/\\times/g, "×")
    .replace(/\\cdot/g, "·")
    .replace(/\\div/g, "÷")
    .replace(/\\approx/g, "≈")
    .replace(/\\pm/g, "±")
    .replace(/\\leq/g, "≤")
    .replace(/\\geq/g, "≥")
    .replace(/\\neq/g, "≠")
    .replace(/\\%/g, "%");

  // Strip inline $...$ wrappers around math expressions (without touching currency like $65.6)
  out = out.replace(/\$([^$\n]*[×÷≈=()+\-/*][^$\n]*)\$/g, "$1");
  return out;
}

/**
 * Parses inline formatting safely without dangerouslySetInnerHTML:
 * - **bold**
 * - *italic*
 * - `code`
 * - *Source: ...*
 */
function renderInline(text: string): React.ReactNode[] {
  const tokens: React.ReactNode[] = [];
  const pattern = /(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g;
  let lastIndex = 0;
  let match;

  while ((match = pattern.exec(text)) !== null) {
    if (match.index > lastIndex) {
      tokens.push(text.substring(lastIndex, match.index));
    }

    const matchedText = match[0];
    if (matchedText.startsWith("**") && matchedText.endsWith("**")) {
      const inner = matchedText.slice(2, -2);
      tokens.push(
        <strong key={`bold-${match.index}`} className="font-semibold text-ink">
          {inner}
        </strong>
      );
    } else if (matchedText.startsWith("`") && matchedText.endsWith("`")) {
      const inner = matchedText.slice(1, -1);
      tokens.push(
        <code key={`code-${match.index}`} className="font-mono text-xs px-1.5 py-0.5 rounded bg-canvas text-ink font-semibold border border-line">
          {inner}
        </code>
      );
    } else if (matchedText.startsWith("*") && matchedText.endsWith("*")) {
      const inner = matchedText.slice(1, -1);
      if (inner.toLowerCase().startsWith("source:") || inner.toLowerCase().startsWith("source")) {
        tokens.push(
          <span key={`src-${match.index}`} className="inline-flex items-center px-1.5 py-0.2 rounded text-[11px] font-mono font-medium bg-canvas text-ink-soft border border-line ml-1">
            {inner}
          </span>
        );
      } else {
        tokens.push(
          <em key={`italic-${match.index}`} className="italic text-ink-soft">
            {inner}
          </em>
        );
      }
    }

    lastIndex = pattern.lastIndex;
  }

  if (lastIndex < text.length) {
    tokens.push(text.substring(lastIndex));
  }

  return tokens.length > 0 ? tokens : [text];
}
