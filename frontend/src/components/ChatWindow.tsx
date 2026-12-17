"use client";

import React, { useState, useRef, useEffect } from "react";
import Link from "next/link";
import { 
  ArrowUp, 
  Square, 
  Paperclip, 
  FileText, 
  RotateCw, 
  Download, 
  Flag, 
  User, 
  Sparkles, 
  ArrowDown, 
  Pencil, 
  ShieldAlert, 
  Building2,
  Copy,
  Check,
  Plus
} from "lucide-react";
import { useChat, Message as MessageType } from "./ChatContext";
import { useSettings } from "./SettingsContext";
import { useToast } from "@/components/ui/Toast";
import { api, ApiError } from "@/lib/api";
import { SourceCitation } from "@/lib/types";

import { Button } from "@/components/ui/Button";
import { StatusBadge, MicroTag, KeyHint } from "@/components/ui/StatusBadge";
import { MarkdownContent } from "./MarkdownContent";
import { EmptyChatState } from "./chat/EmptyChatState";
import { EvidenceDrawer } from "./chat/EvidenceDrawer";
import { CalculationCard } from "./chat/CalculationCard";
import { AbstentionCard } from "./chat/AbstentionCard";
import { ErrorCard } from "@/components/ui/ErrorCard";

export function ChatWindow() {
  const { 
    messages, 
    setMessages, 
    conversationId, 
    setConversationId, 
    isLoading, 
    setIsLoading, 
    addCalculation, 
    clearChat 
  } = useChat();

  const { workspaceId, companyId, isLoaded } = useSettings();
  const { toast } = useToast();

  const [input, setInput] = useState("");
  const [lastSentQuery, setLastSentQuery] = useState("");
  const [error, setError] = useState<{ kind: string; message: string; hint?: string } | null>(null);

  // Evidence Drawer state
  const [activeSources, setActiveSources] = useState<SourceCitation[]>([]);
  const [isEvidenceDrawerOpen, setIsEvidenceDrawerOpen] = useState(false);
  const [selectedCitationIndex, setSelectedCitationIndex] = useState(0);

  // Scroll state
  const scrollContainerRef = useRef<HTMLDivElement>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const [showJumpToLatest, setShowJumpToLatest] = useState(false);
  const followLatestRef = useRef(true);
  const renderFrameRef = useRef<number | null>(null);
  const [streamStage, setStreamStage] = useState("Preparing your answer…");

  // Composer ref
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const abortControllerRef = useRef<AbortController | null>(null);

  useEffect(() => () => {
    abortControllerRef.current?.abort();
    if (renderFrameRef.current !== null) cancelAnimationFrame(renderFrameRef.current);
  }, []);

  useEffect(() => {
    if (messages.length === 0) abortControllerRef.current?.abort();
  }, [messages.length]);

  // Auto-resize textarea up to 8 rows
  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
      textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 220)}px`;
    }
  }, [input]);

  // Read URL query prompt if navigated from suggestions/documents
  useEffect(() => {
    if (typeof window !== "undefined") {
      const params = new URLSearchParams(window.location.search);
      const promptParam = params.get("prompt");
      if (promptParam) {
        setInput(promptParam);
        textareaRef.current?.focus();
      }
    }
  }, []);

  // Scroll listener for "Jump to latest"
  const handleScroll = () => {
    if (!scrollContainerRef.current) return;
    const { scrollTop, scrollHeight, clientHeight } = scrollContainerRef.current;
    const distanceFromBottom = scrollHeight - scrollTop - clientHeight;
    followLatestRef.current = distanceFromBottom <= 120;
    setShowJumpToLatest(distanceFromBottom > 120);
  };

  const scrollToBottom = (behavior: ScrollBehavior = "smooth") => {
    const container = scrollContainerRef.current;
    if (container) container.scrollTo({ top: container.scrollHeight, behavior });
  };

  useEffect(() => {
    if (followLatestRef.current) {
      scrollToBottom("auto");
    }
  }, [messages, isLoading]);

  const handleSubmit = async (e?: React.FormEvent, promptOverride?: string) => {
    if (e) e.preventDefault();

    const messageToSend = (promptOverride || input).trim();
    if (!messageToSend || isLoading) return;

    if (!isLoaded || !workspaceId || !companyId) {
      setError({
        kind: "Scope required",
        message: "Please configure workspace and company IDs in Settings first.",
        hint: "Navigate to /settings or /login to select a valid data scope.",
      });
      return;
    }

    setInput("");
    setLastSentQuery(messageToSend);
    setError(null);
    setStreamStage("Preparing your answer…");
    followLatestRef.current = true;
    setShowJumpToLatest(false);

    const userMsgId = Date.now().toString();
    const assistantMsgId = (Date.now() + 1).toString();

    // Mount user message and immediate streaming assistant message
    setMessages((prev) => [
      ...prev,
      { id: userMsgId, role: "user", content: messageToSend },
      { id: assistantMsgId, role: "assistant", content: "", isStreaming: true },
    ]);
    setIsLoading(true);

    const controller = new AbortController();
    abortControllerRef.current = controller;

    let accumulatedText = "";
    let metadataData: any = null;
    let tokensReceivedCount = 0;
    const cancelRender = () => {
      if (renderFrameRef.current !== null) cancelAnimationFrame(renderFrameRef.current);
      renderFrameRef.current = null;
    };

    try {
      await api.chatStream(
        {
          workspace_id: workspaceId,
          company_id: companyId,
          conversation_id: conversationId,
          message: messageToSend,
        },
        {
          onToken: (token) => {
            if (controller.signal.aborted || abortControllerRef.current !== controller) return;
            tokensReceivedCount++;
            accumulatedText += token;
            // Coalesce a burst of tokens into one paint instead of rerendering
            // every message and scrolling for every individual token.
            if (renderFrameRef.current !== null) return;
            renderFrameRef.current = requestAnimationFrame(() => {
            renderFrameRef.current = null;
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId
                  ? {
                      ...m,
                      content: accumulatedText,
                      isStreaming: true,
                      response: metadataData
                        ? {
                            answer: accumulatedText,
                            conversation_id: metadataData.conversation_id || conversationId,
                            status: "success",
                            abstained: false,
                            sources: metadataData.sources || [],
                            calculations: metadataData.calculations,
                            cached: metadataData.cached === true,
                            validation_status: "PENDING",
                          }
                        : m.response,
                    }
                  : m
              )
            );
            });
          },
          onStatus: (stage) => {
            if (!controller.signal.aborted && abortControllerRef.current === controller) setStreamStage(stage);
          },
          onMetadata: (meta) => {
            if (controller.signal.aborted || abortControllerRef.current !== controller) return;
            metadataData = meta;
            if (meta.conversation_id) setConversationId(meta.conversation_id);
            if (meta.calculations) addCalculation(meta.calculations, messageToSend, meta.sources || []);
          },
          onDone: (doneData) => {
            if (controller.signal.aborted || abortControllerRef.current !== controller) return;
            cancelRender();
            setIsLoading(false);
            if (doneData.conversation_id) setConversationId(doneData.conversation_id);
            if (doneData.calculations) addCalculation(doneData.calculations, messageToSend, doneData.sources || []);

            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId
                  ? {
                      ...m,
                      content: doneData.answer || accumulatedText,
                      isStreaming: false,
                      response: { ...doneData, cached: metadataData?.cached === true || doneData.cached === true },
                    }
                  : m
              )
            );
          },
          onError: (streamErr) => {
            cancelRender();
            setIsLoading(false);
            setError({
              kind: "Streaming Error",
              message: streamErr.message,
              hint: "Check network connection or backend status.",
            });
            setMessages((prev) =>
              prev.map((m) => (m.id === assistantMsgId ? { ...m, isStreaming: false } : m))
            );
          },
        },
        controller.signal
      );
    } catch (err: any) {
      if (abortControllerRef.current !== controller) return;
      cancelRender();
      setIsLoading(false);

      if (err.name === "AbortError") {
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantMsgId
              ? {
                  ...m,
                  content: accumulatedText || "Request cancelled. No answer was returned.",
                  isStreaming: false,
                }
              : m
          )
        );
        return;
      }

      // Fall back only if this server does not implement streaming. Retrying an
      // LLM error or dropped connection silently could generate/pay twice.
      if (tokensReceivedCount === 0 && err instanceof ApiError && [404, 405].includes(err.status)) {
        try {
          setIsLoading(true);
          const fallbackRes = await api.chat({
            workspace_id: workspaceId,
            company_id: companyId,
            conversation_id: conversationId,
            message: messageToSend,
          }, controller.signal);

          if (fallbackRes.conversation_id) setConversationId(fallbackRes.conversation_id);
          if (fallbackRes.calculations) addCalculation(fallbackRes.calculations, messageToSend, fallbackRes.sources || []);

          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantMsgId
                ? {
                    ...m,
                    content: fallbackRes.answer,
                    isStreaming: false,
                    response: fallbackRes,
                  }
                : m
            )
          );
          return;
        } catch (fallbackErr: any) {
          setError({
            kind: fallbackErr instanceof ApiError ? `HTTP ${fallbackErr.status}` : "Network Error",
            message: fallbackErr.message || "Failed to reach backend.",
            hint: "Please verify backend server is running at configured base URL.",
          });
          setMessages((prev) => prev.filter((m) => m.id !== assistantMsgId));
        }
      } else {
        setError({
          kind: tokensReceivedCount ? "Connection Interrupted" : "Unable to start response",
          message: err.message || "Stream connection closed unexpectedly.",
        });
        setMessages((prev) =>
          prev.map((m) => (m.id === assistantMsgId ? { ...m, content: accumulatedText || m.content, isStreaming: false } : m))
        );
      }
    } finally {
      if (abortControllerRef.current === controller) {
        cancelRender();
        setIsLoading(false);
        abortControllerRef.current = null;
      }
    }
  };

  const handleCancel = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
  };

  const handleOpenEvidence = (sources: SourceCitation[], initialIndex: number = 0) => {
    setActiveSources(sources);
    setSelectedCitationIndex(initialIndex);
    setIsEvidenceDrawerOpen(true);
  };

  const handleExportMarkdown = (msg: MessageType) => {
    const filename = `financial-analyst-response-${Date.now()}.md`;
    let content = `# Finance Intelligent Analyst Response\n\n${msg.content}\n\n`;

    if (msg.response?.sources && msg.response.sources.length > 0) {
      content += `## Attested Sources\n`;
      msg.response.sources.forEach((s) => {
        content += `- **${s.source_filename}** (p.${s.page || "N/A"}): "${s.excerpt || ""}"\n`;
      });
      content += `\n*Generated from retrieved evidence; verify against source documents.*\n`;
    }

    const blob = new Blob([content], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    link.click();
    URL.revokeObjectURL(url);
    toast("Exported answer as Markdown", "success");
  };

  const handleCopyAnswer = (text: string) => {
    navigator.clipboard.writeText(text);
    toast("Answer copied to clipboard", "success");
  };

  const handleCopyWithSources = (msg: MessageType) => {
    let text = `${msg.content}\n\n--- Sources ---\n`;
    if (msg.response?.sources && msg.response.sources.length > 0) {
      msg.response.sources.forEach((s) => {
        text += `• ${s.source_filename} (p.${s.page || "N/A"}): ${s.excerpt || ""}\n`;
      });
    }
    text += `\nGenerated from retrieved evidence; verify against the source documents.`;
    navigator.clipboard.writeText(text);
    toast("Answer with sources copied", "success");
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.nativeEvent.isComposing) return;
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    } else if (e.key === "Escape") {
      textareaRef.current?.blur();
    } else if (e.key === "ArrowUp" && input === "" && lastSentQuery) {
      e.preventDefault();
      setInput(lastSentQuery);
    }
  };

  return (
    <div className="flex flex-col h-[calc(100dvh-10rem)] min-h-96 relative w-full min-w-0">
      {/* Session Active Top Indicator */}
      {messages.length > 0 && (
        <div className="flex items-center justify-between pb-3 mb-2 border-b border-line text-xs">
          <div className="flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-emerald-600 animate-pulse" />
            <span className="font-semibold text-ink">Conversation active</span>
            <MicroTag variant="lime">Session only</MicroTag>
          </div>

          <div className="flex items-center gap-2">
            <span className="text-[11px] font-mono text-ink-soft">
              Scope: {companyId.toUpperCase()}
            </span>
            <button
              onClick={clearChat}
              className="inline-flex items-center gap-1 text-[11px] font-medium text-ink-soft hover:text-ink px-2.5 py-1 rounded-full bg-surface border border-line"
              title="Clear conversation history"
            >
              <Plus size={12} />
              <span>New chat</span>
            </button>
          </div>
        </div>
      )}

      {/* Main Scrollable Messages Container */}
      <div
        ref={scrollContainerRef}
        onScroll={handleScroll}
        className="flex-1 min-h-0 overflow-y-auto overscroll-contain space-y-6 pb-6 pr-1"
      >
        {messages.length === 0 ? (
          <EmptyChatState onSelectPrompt={(p) => {
            setInput(p);
            textareaRef.current?.focus();
          }} />
        ) : (
          messages.map((msg) => (
            <React.Fragment key={msg.id}>
              {msg.role === "user" ? (
                /* User Bubble */
                <div className="flex items-start gap-2.5 max-w-[85%] ml-auto justify-end">
                  <div className="bg-pink text-ink rounded-3xl rounded-tr-xs px-5 py-3.5 shadow-xs border border-line/60 text-xs sm:text-sm font-medium leading-relaxed whitespace-pre-wrap">
                    {msg.content}
                    <div className="flex items-center justify-end gap-2 pt-2 text-[10px] text-ink-soft/70">
                      <button
                        onClick={() => {
                          setInput(msg.content);
                          textareaRef.current?.focus();
                        }}
                        className="hover:text-ink inline-flex items-center gap-1"
                        title="Edit and resend"
                      >
                        <Pencil size={11} />
                        <span>Edit</span>
                      </button>
                    </div>
                  </div>
                  <div className="w-7 h-7 rounded-full bg-ink text-white flex items-center justify-center shrink-0 text-xs font-bold mt-1">
                    <User size={13} />
                  </div>
                </div>
              ) : (
                /* Assistant Card */
                <div className="bg-surface rounded-3xl border border-line shadow-xs p-5 sm:p-6 space-y-4 max-w-3xl w-full animate-in fade-in duration-150">
                  {/* Header Row */}
                  <div className="flex items-center justify-between pb-2 border-b border-line text-xs">
                    <div className="flex items-center gap-2">
                      <div className="w-7 h-7 rounded-full bg-lime border border-ink flex items-center justify-center text-ink shrink-0">
                        <Sparkles size={13} strokeWidth={2.25} />
                      </div>
                      <span className="font-semibold text-ink">Finance Analyst</span>
                      {msg.response?.latency_ms && (
                        <span className="text-[10px] font-mono text-ink-soft">
                          ({Math.round(msg.response.latency_ms)}ms)
                        </span>
                      )}
                    </div>

                    {/* Validation Badge based on verified backend values */}
                    <div className="flex flex-wrap items-center justify-end gap-2">
                    {msg.response?.cached && (
                      <StatusBadge label="Cached" status="neutral" title="This answer was reused from the backend semantic cache." />
                    )}
                    {msg.isStreaming ? (
                      <span className="inline-flex items-center gap-1.5 text-[11px] font-mono text-ink-soft">
                        <span className="w-1.5 h-1.5 rounded-full bg-lime border border-ink animate-ping" />
                        <span>{msg.content ? streamStage === "Checking figures and sources…" ? "Validating draft…" : "Draft · not yet validated" : streamStage}</span>
                      </span>
                    ) : msg.response?.abstained ? (
                      <StatusBadge label="Insufficient evidence" status="uncertain" title="The available evidence did not support a complete answer." />
                    ) : msg.response?.validation_status ? (
                      <ValidationBadge status={msg.response.validation_status} />
                    ) : null}
                    </div>
                  </div>

                  {/* Abstention Card if Refused */}
                  {msg.response?.abstained && (
                    <AbstentionCard
                      reason={msg.response.abstention_reason}
                      onNarrowQuery={() => {
                        setInput("Narrow to a specific reporting period: ");
                        textareaRef.current?.focus();
                      }}
                      onOpenSources={() => handleOpenEvidence(msg.response?.sources || [])}
                      hasSources={(msg.response?.sources?.length ?? 0) > 0}
                    />
                  )}

                  {/* Answer Text */}
                  <MarkdownContent content={msg.content} isStreaming={msg.isStreaming} statusText={msg.isStreaming ? streamStage : undefined} />

                  {/* Calculation Card if present */}
                  {msg.response?.calculations && (
                    <CalculationCard calculation={msg.response.calculations} />
                  )}

                  {/* Sources Row */}
                  {!msg.isStreaming && msg.response?.sources && msg.response.sources.length > 0 && (
                    <div className="pt-2 border-t border-line space-y-2">
                      <div className="flex items-center justify-between">
                        <button
                          onClick={() => handleOpenEvidence(msg.response!.sources)}
                          className="inline-flex items-center gap-1.5 text-xs font-semibold text-ink hover:text-ink-soft transition-colors"
                        >
                          <FileText size={13} />
                          <span>{msg.response.sources.length} sources</span>
                        </button>
                      </div>

                      <div className="flex flex-wrap gap-1.5">
                        {msg.response.sources.slice(0, 4).map((src, idx) => (
                          <button
                            key={idx}
                            onClick={() => handleOpenEvidence(msg.response!.sources, idx)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-canvas hover:bg-black/5 text-[11px] text-ink font-mono border border-line transition-colors"
                          >
                            <span className="truncate max-w-[140px]">{src.source_filename}</span>
                            {src.page && <span className="text-ink-soft">· p.{src.page}</span>}
                          </button>
                        ))}
                        {msg.response.sources.length > 4 && (
                          <button
                            onClick={() => handleOpenEvidence(msg.response!.sources, 4)}
                            className="px-2 py-1 rounded-full bg-canvas text-[11px] font-semibold text-ink-soft hover:text-ink border border-line"
                          >
                            +{msg.response.sources.length - 4} more
                          </button>
                        )}
                      </div>
                    </div>
                  )}

                  {/* Action Row */}
                  {!msg.isStreaming && msg.content && (
                    <div className="pt-3 border-t border-line flex flex-wrap items-center justify-between gap-2 text-xs text-ink-soft">
                      <div className="flex items-center gap-3">
                        <button
                          onClick={() => handleCopyAnswer(msg.content)}
                          className="hover:text-ink inline-flex items-center gap-1 transition-colors"
                          title="Copy Answer"
                        >
                          <Copy size={12} />
                          <span>Copy</span>
                        </button>

                        <button
                          onClick={() => handleCopyWithSources(msg)}
                          className="hover:text-ink inline-flex items-center gap-1 transition-colors"
                          title="Copy with sources"
                        >
                          <span>Copy with sources</span>
                        </button>

                        <button
                          onClick={() => handleSubmit(undefined, lastSentQuery)}
                          className="hover:text-ink inline-flex items-center gap-1 transition-colors"
                          title="Regenerate response"
                        >
                          <RotateCw size={12} />
                          <span>Regenerate</span>
                        </button>

                        <button
                          onClick={() => handleExportMarkdown(msg)}
                          className="hover:text-ink inline-flex items-center gap-1 transition-colors"
                          title="Export as Markdown"
                        >
                          <Download size={12} />
                          <span>Export</span>
                        </button>
                      </div>

                      {/* Disabled Report Issue */}
                      <button
                        disabled
                        title="Requires a feedback endpoint (not available yet)"
                        className="inline-flex items-center gap-1 text-[11px] text-ink-soft/40 cursor-not-allowed"
                      >
                        <Flag size={11} />
                        <span>Report issue</span>
                      </button>
                    </div>
                  )}

                  {/* Suggested Follow-ups (Static templates, labeled Suggestions) */}
                  {!msg.isStreaming && (
                    <div className="pt-2 text-xs space-y-1.5">
                      <span className="text-[10px] uppercase font-semibold tracking-wider text-ink-soft">
                        Suggestions
                      </span>
                      <div className="flex flex-wrap gap-2">
                        {[
                          "Which reporting period does this figure refer to?",
                          "Show supporting evidence for this figure",
                          "Compare this metric against the previous quarter",
                        ].map((sug, i) => (
                          <button
                            key={i}
                            onClick={() => {
                              setInput(sug);
                              textareaRef.current?.focus();
                            }}
                            className="px-3 py-1 rounded-full bg-canvas/60 hover:bg-canvas text-[11px] text-ink border border-line transition-colors text-left"
                          >
                            {sug}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </React.Fragment>
          ))
        )}

        {/* Global Loading Shimmer when waiting for initial tokens */}

        {/* Error Card */}
        {error && (
          <ErrorCard
            title={error.kind}
            message={error.message}
            recoveryHint={error.hint}
            onRetry={() => handleSubmit(undefined, lastSentQuery)}
            onDismiss={() => setError(null)}
          />
        )}

        <div ref={bottomRef} />
      </div>

      {/* Jump to latest button */}
      {showJumpToLatest && (
        <button
          onClick={() => { followLatestRef.current = true; setShowJumpToLatest(false); scrollToBottom("smooth"); }}
          className="absolute bottom-28 right-6 z-30 inline-flex items-center gap-1 px-3 py-1.5 rounded-full bg-surface-pure border border-ink text-xs font-semibold text-ink shadow-lg hover:-translate-y-px transition-transform"
        >
          <ArrowDown size={13} />
          <span>Jump to latest</span>
        </button>
      )}

      {/* Floating Bottom Composer */}
      <div className="shrink-0 pt-3 sm:pt-4 bg-canvas z-20">
        <form
          onSubmit={handleSubmit}
          className="bg-surface-pure rounded-3xl border border-line shadow-[0_4px_24px_rgba(0,0,0,0.06)] p-2.5 focus-within:border-ink transition-all"
        >
          <textarea
            ref={textareaRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            maxLength={4000}
            rows={1}
            placeholder="Ask about revenue, growth, margins, periods, or metrics in your filings…"
            className="w-full bg-transparent text-ink placeholder:text-ink-soft/60 px-3 py-2 text-xs sm:text-sm resize-none focus:outline-none max-h-48 leading-relaxed font-sans"
          />

          <div className="flex items-center justify-between pt-1 px-2 border-t border-line/50">
            <div className="flex items-center gap-2">
              <Link href="/documents">
                <button
                  type="button"
                  className="p-1.5 rounded-full hover:bg-canvas text-ink-soft hover:text-ink transition-colors"
                  title="Upload documents to search them"
                >
                  <Paperclip size={15} />
                </button>
              </Link>

              <span className="hidden sm:inline text-[11px] text-ink-soft font-mono">
                {companyId.toUpperCase()}
              </span>
            </div>

            <div className="flex items-center gap-2">
              {input.length > 3500 && (
                <span className="text-[10px] text-ink-soft font-mono">
                  {input.length}/4000
                </span>
              )}

              {isLoading ? (
                <button
                  type="button"
                  onClick={handleCancel}
                  className="w-8 h-8 rounded-full bg-rose-600 text-white flex items-center justify-center hover:bg-rose-700 transition-colors shadow-xs"
                  title="Cancel request"
                  aria-label="Cancel request"
                >
                  <Square size={12} fill="currentColor" />
                </button>
              ) : (
                <button
                  type="submit"
                  disabled={!input.trim()}
                  className="w-8 h-8 rounded-full bg-lime border border-ink text-ink flex items-center justify-center hover:-translate-y-px active:translate-y-0 disabled:opacity-40 disabled:pointer-events-none transition-all shadow-xs"
                  title="Send question"
                  aria-label="Send question"
                >
                  <ArrowUp size={15} strokeWidth={2.5} />
                </button>
              )}
            </div>
          </div>
        </form>

        <div className="flex items-center justify-between pt-1.5 px-3 text-[10px] text-ink-soft">
          <span>Answers may be limited by available evidence.</span>
          <span className="hidden sm:inline">
            <KeyHint>Enter</KeyHint> send · <KeyHint>Shift+Enter</KeyHint> newline
          </span>
        </div>
      </div>

      {/* Evidence Drawer */}
      <EvidenceDrawer
        isOpen={isEvidenceDrawerOpen}
        onClose={() => setIsEvidenceDrawerOpen(false)}
        sources={activeSources}
        initialActiveIndex={selectedCitationIndex}
      />
    </div>
  );
}

function ValidationBadge({ status }: { status: string }) {
  const norm = status.toUpperCase();

  if (norm === "PASS") {
    return (
      <StatusBadge
        label="Validated"
        status="pass"
        title="The backend's validation step passed for this answer. Always verify critical figures against sources."
      />
    );
  }
  if (norm === "FAIL") {
    return <StatusBadge label="Validation failed" status="fail" />;
  }
  if (norm === "UNCERTAIN") {
    return <StatusBadge label="Needs review" status="uncertain" />;
  }
  if (norm === "NOT_APPLICABLE") {
    return <StatusBadge label="No validation required" status="not_applicable" />;
  }

  // Unknown value renders raw value
  return <StatusBadge label={status} status="neutral" />;
}
