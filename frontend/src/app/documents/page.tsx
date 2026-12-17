"use client";

import React, { useState, useRef, useEffect, useCallback } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useDocuments } from "@/components/DocumentContext";
import { useSettings } from "@/components/SettingsContext";
import { api, ApiError, DocumentUploadResponse } from "@/lib/api";
import { 
  UploadCloud, 
  FileText, 
  CheckCircle2, 
  AlertCircle, 
  AlertTriangle, 
  Loader2, 
  X, 
  RotateCw, 
  ArrowUpRight, 
  ChevronDown, 
  ChevronUp, 
  Trash2,
  Database
} from "lucide-react";

import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { StatusBadge, MicroTag } from "@/components/ui/StatusBadge";
import { ErrorCard } from "@/components/ui/ErrorCard";

interface DbDoc {
  document_id: string;
  filename: string;
  workspace_id: string;
  company_id: string;
  evidence_count: number;
  chunks_count: number;
  created_at?: string;
  status: string;
}

const SUPPORTED_EXTS = [".pdf", ".docx", ".pptx", ".jpg", ".jpeg", ".png", ".webp"];
const MAX_FILE_SIZE = 50 * 1024 * 1024; // 50MB

export default function DocumentsPage() {
  const router = useRouter();
  const { documents, addDocument, removeDocument } = useDocuments();
  const { workspaceId, companyId, isLoaded } = useSettings();

  const [files, setFiles] = useState<File[]>([]);
  const [progress, setProgress] = useState<{ current: number; total: number; name: string } | null>(null);
  const [batchSummary, setBatchSummary] = useState<string | null>(null);
  const [isDragOver, setIsDragOver] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [error, setError] = useState<{ message: string; hint?: string } | null>(null);
  const [uploadResult, setUploadResult] = useState<DocumentUploadResponse | null>(null);

  // DB documents
  const [dbDocuments, setDbDocuments] = useState<DbDoc[]>([]);
  const [isLoadingDb, setIsLoadingDb] = useState(false);

  // Raw details expander
  const [expandedDetailsId, setExpandedDetailsId] = useState<string | null>(null);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const abortControllerRef = useRef<AbortController | null>(null);

  const fetchDbDocuments = useCallback(async () => {
    if (!workspaceId) return;
    setIsLoadingDb(true);
    try {
      const docs = await api.getDocuments(workspaceId, companyId || undefined);
      setDbDocuments(docs);
    } catch (e) {
      console.warn("Failed to fetch documents from database:", e);
    } finally {
      setIsLoadingDb(false);
    }
  }, [workspaceId, companyId]);

  useEffect(() => {
    if (isLoaded) {
      fetchDbDocuments();
    }
  }, [isLoaded, fetchDbDocuments]);

  const validateFile = (selectedFile: File): string | null => {
    const ext = "." + selectedFile.name.split(".").pop()?.toLowerCase();
    if (!SUPPORTED_EXTS.includes(ext)) {
      return `Unsupported format. Supported: ${SUPPORTED_EXTS.join(", ")}`;
    }
    if (selectedFile.size > MAX_FILE_SIZE) {
      return `File exceeds maximum allowed size of 50MB (${(selectedFile.size / 1024 / 1024).toFixed(1)}MB).`;
    }
    return null;
  };

  const fileKey = (file: File) => `${file.name}:${file.size}:${file.lastModified}`;

  const handleFileSelect = (selectedFiles: FileList | File[]) => {
    if (isUploading) return;
    setError(null);
    setUploadResult(null);
    setBatchSummary(null);
    const valid: File[] = [];
    const rejected: string[] = [];
    Array.from(selectedFiles).forEach((file) => {
      const issue = validateFile(file);
      if (issue) rejected.push(`${file.name}: ${issue}`);
      else valid.push(file);
    });
    setFiles((previous) => Array.from(new Map([...previous, ...valid].map((file) => [fileKey(file), file])).values()));
    if (rejected.length) setError({ message: rejected.join("\n") });
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragOver(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      handleFileSelect(e.dataTransfer.files);
    }
  };

  const handleUpload = async () => {
    if (!files.length || isUploading) return;

    if (!workspaceId || !companyId) {
      setError({
        message: "Workspace and Company scope must be configured in Settings before uploading.",
      });
      return;
    }

    setIsUploading(true);
    setError(null);
    setUploadResult(null);
    setBatchSummary(null);

    const controller = new AbortController();
    abortControllerRef.current = controller;
    let succeeded = 0;
    const failures: string[] = [];

    try {
      for (const [index, file] of files.entries()) {
        if (controller.signal.aborted) break;
        setProgress({ current: index + 1, total: files.length, name: file.name });
        try {
          const res = await api.uploadDocument(file, workspaceId, companyId, controller.signal);
          setUploadResult(res);
          addDocument(file.name, res);
          succeeded += 1;
          setFiles((pending) => pending.filter((item) => fileKey(item) !== fileKey(file)));
        } catch (err: unknown) {
          if (controller.signal.aborted) break;
          failures.push(`${file.name}: ${err instanceof Error ? err.message : "Failed to process document."}`);
        }
      }
      setBatchSummary(`${succeeded} of ${files.length} documents processed${controller.signal.aborted ? "; batch cancelled" : ""}. Unprocessed files remain in the queue.`);
      if (failures.length || controller.signal.aborted) setError({
        message: failures.join("\n") || "Upload cancelled.",
        hint: "The current file may have reached the server. Refresh the document list before retrying; cancellation does not undo server processing.",
      });
    } finally {
      setIsUploading(false);
      setProgress(null);
      abortControllerRef.current = null;
      void fetchDbDocuments();
    }
  };

  const handleCancelUpload = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
  };

  const formatFileSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  return (
    <div className="space-y-8 w-full min-w-0">
      {/* Header */}
      <div className="space-y-2">
        <div className="flex items-center gap-2">
          <h1 className="text-3xl sm:text-4xl font-light tracking-tight text-ink">
            Documents
          </h1>
          <MicroTag variant="lime">Session list only</MicroTag>
        </div>
        <p className="text-xs sm:text-sm text-ink-soft leading-relaxed max-w-xl">
          Upload financial reports together and track processing for each document.
        </p>
      </div>

      {/* Upload Dropzone Card */}
      <Card className="space-y-6 bg-surface">
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setIsDragOver(true);
          }}
          onDragLeave={() => setIsDragOver(false)}
          onDrop={handleDrop}
          onClick={() => { if (!isUploading) fileInputRef.current?.click(); }}
          className={`border-2 border-dashed rounded-3xl p-8 sm:p-12 text-center transition-all cursor-pointer select-none ${
            isDragOver
              ? "border-ink bg-lime-tint"
              : files.length
              ? "border-ink/60 bg-surface-pure"
              : "border-line hover:border-ink hover:bg-canvas/50"
          }`}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              if (!isUploading) fileInputRef.current?.click();
            }
          }}
        >
          <input
            ref={fileInputRef}
            type="file"
            multiple
            disabled={isUploading}
            aria-label="Choose financial documents or images"
            accept={SUPPORTED_EXTS.join(",")}
            className="hidden"
            onChange={(e) => {
              if (e.target.files) {
                handleFileSelect(e.target.files);
              }
              e.target.value = "";
            }}
          />

          <div className="flex flex-col items-center justify-center space-y-3">
            <div className="w-12 h-12 rounded-full bg-pink border border-line flex items-center justify-center text-ink shadow-xs">
              <UploadCloud size={20} strokeWidth={1.75} />
            </div>

            <div className="space-y-1">
              <p className="text-sm font-semibold text-ink">
                Drag files here or choose documents and images
              </p>
              <p className="text-xs text-ink-soft">
                Select multiple files with Ctrl or Shift. <span className="font-mono">{SUPPORTED_EXTS.join(", ")}</span> · Max 50MB per file
              </p>
            </div>
          </div>
        </div>

        {/* Selected File Card */}
        {files.map((file) => (
          <div key={fileKey(file)} className="p-4 rounded-2xl bg-surface-pure border border-line flex items-center justify-between gap-3 shadow-xs">
            <div className="flex items-center gap-3 min-w-0">
              <div className="w-9 h-9 rounded-xl bg-canvas border border-line flex items-center justify-center text-ink shrink-0">
                <FileText size={16} />
              </div>
              <div className="min-w-0">
                <p className="text-xs font-bold text-ink truncate">
                  {file.name}
                </p>
                <p className="text-[11px] text-ink-soft font-mono">
                  {formatFileSize(file.size)} · {file.type || "Document"}
                </p>
              </div>
            </div>

            <button
              onClick={() => {
                setFiles((pending) => pending.filter((item) => fileKey(item) !== fileKey(file)));
                setUploadResult(null);
                setError(null);
              }}
              disabled={isUploading}
              className="p-1.5 rounded-full hover:bg-canvas text-ink-soft hover:text-ink transition-colors disabled:opacity-40"
              title="Remove file"
              aria-label={`Remove ${file.name}`}
            >
              <X size={16} />
            </button>
          </div>
        ))}

        {batchSummary && <p role="status" className="text-sm text-ink-soft">{batchSummary}</p>}

        {/* Action Buttons */}
        <div className="flex flex-wrap items-center justify-end gap-3 pt-2">
          {files.length > 0 && !isUploading && (
            <Button
              variant="outline"
              onClick={() => fileInputRef.current?.click()}
              className="text-xs py-2 px-4 h-10"
            >
              Add more files
            </Button>
          )}

          {isUploading ? (
            <Button
              variant="outline"
              onClick={handleCancelUpload}
              className="text-xs py-2 px-4 h-10 border-rose-300 text-rose-800 hover:bg-rose-50"
            >
              Cancel upload
            </Button>
          ) : (
            <Button
              variant="primary-lime"
              onClick={handleUpload}
              disabled={!files.length}
              className="text-xs py-2 px-5 h-10"
              icon={<UploadCloud size={14} />}
            >
              Upload and process{files.length ? ` (${files.length})` : ""}
            </Button>
          )}
        </div>

        {/* Indeterminate Server Processing State */}
        {isUploading && (
          <div className="p-5 rounded-2xl bg-canvas border border-line flex items-center gap-3 animate-in fade-in">
            <Loader2 className="w-5 h-5 text-ink animate-spin shrink-0" />
            <div className="text-xs space-y-0.5">
              <p role="status" className="font-semibold text-ink">Processing {progress?.current} of {progress?.total}: {progress?.name}</p>
              <p className="text-ink-soft">
                Extracting textual evidence, parsing tabular disclosures, and indexing vector embeddings. This can take a while.
              </p>
            </div>
          </div>
        )}

        {/* Upload Result Card (from REAL response only) */}
        {uploadResult && (
          <div className="p-5 rounded-2xl bg-surface-pure border border-line shadow-xs space-y-3">
            <div className="flex items-start justify-between">
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <CheckCircle2 size={16} className="text-emerald-600" />
                  <span className="text-xs font-bold text-ink">Upload Processed</span>
                  <MicroTag variant="success">{uploadResult.status}</MicroTag>
                </div>
                <p className="text-xs text-ink-soft font-mono">
                  Document ID: {uploadResult.document_id}
                </p>
              </div>

              <Link
                href={`/ask?prompt=${encodeURIComponent(`Summarize the contents of "${uploadResult.filename}".`)}`}
              >
                <Button variant="outline" className="text-xs py-1 px-3 h-8" icon={<ArrowUpRight size={12} />}>
                  Ask about this
                </Button>
              </Link>
            </div>

            {/* Duplicate File Alert Banner */}
            {uploadResult.is_duplicate && (
              <div className="p-3 rounded-xl bg-amber-50 border border-amber-300 text-xs text-amber-950 flex items-start gap-2">
                <AlertTriangle size={15} className="text-amber-700 shrink-0 mt-0.5" />
                <div>
                  <span className="font-bold">File already indexed in database.</span> Redundant re-indexing bypassed to prevent corpus duplication.
                </div>
              </div>
            )}

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 pt-2 border-t border-line text-center">
              <div className="p-2 rounded-xl bg-canvas">
                <div className="text-[10px] text-ink-soft uppercase font-semibold">Evidence Extracted</div>
                <div className="text-sm font-bold font-mono text-ink">{uploadResult.evidence_count}</div>
              </div>
              <div className="p-2 rounded-xl bg-canvas">
                <div className="text-[10px] text-ink-soft uppercase font-semibold">Chunks Indexed</div>
                <div className="text-sm font-bold font-mono text-ink">{uploadResult.chunks_count}</div>
              </div>
              <div className="p-2 rounded-xl bg-canvas">
                <div className="text-[10px] text-ink-soft uppercase font-semibold">Scope Workspace</div>
                <div className="text-xs font-mono text-ink truncate">{uploadResult.workspace_id}</div>
              </div>
              <div className="p-2 rounded-xl bg-canvas">
                <div className="text-[10px] text-ink-soft uppercase font-semibold">Scope Company</div>
                <div className="text-xs font-mono text-ink uppercase">{uploadResult.company_id}</div>
              </div>
            </div>

            {uploadResult.message && (
              <p className="text-[11px] text-ink-soft italic pt-1 border-t border-line">
                Note: {uploadResult.message}
              </p>
            )}
          </div>
        )}

        {/* Error State */}
        {error && (
          <ErrorCard
            title="Some documents need attention"
            message={error.message}
            recoveryHint={error.hint}
            onRetry={files.length && !isUploading ? handleUpload : undefined}
            onDismiss={() => setError(null)}
          />
        )}
      </Card>

      {/* Uploaded in This Session Table */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div className="space-y-0.5">
            <h3 className="text-base font-semibold text-ink">Uploaded in this session</h3>
            <p className="text-xs text-ink-soft">Session audit log stored in this browser tab only</p>
          </div>
          <MicroTag variant="neutral">{documents.length} files</MicroTag>
        </div>

        {documents.length === 0 ? (
          <div className="p-8 rounded-3xl bg-surface border border-line text-center text-xs text-ink-soft">
            No documents uploaded in this browser session.
          </div>
        ) : (
          <div className="bg-surface rounded-3xl border border-line divide-y divide-line overflow-hidden shadow-xs">
            {documents.map((doc) => {
              const isExpanded = expandedDetailsId === doc.id;
              return (
                <div key={doc.id} className="p-4 space-y-2">
                  <div className="flex items-center justify-between gap-3">
                    <div className="flex items-center gap-2.5 min-w-0">
                      <FileText size={16} className="text-ink-soft shrink-0" />
                      <div className="min-w-0">
                        <p className="text-xs font-bold text-ink truncate">{doc.name}</p>
                        <p className="text-[10px] font-mono text-ink-soft">
                          {new Date(doc.uploadTime).toLocaleTimeString()} · Status: {doc.response.status}
                        </p>
                      </div>
                    </div>

                    <div className="flex items-center gap-2 shrink-0">
                      <Link
                        href={`/ask?prompt=${encodeURIComponent(`Summarize the key metrics in ${doc.name}`)}`}
                      >
                        <Button
                          variant="ghost"
                          className="text-[11px] py-1 px-2.5 h-7"
                          icon={<ArrowUpRight size={11} />}
                        >
                          Ask about this
                        </Button>
                      </Link>

                      <button
                        onClick={() => setExpandedDetailsId(isExpanded ? null : doc.id)}
                        className="p-1 rounded-full hover:bg-canvas text-ink-soft"
                        title="View response details"
                      >
                        {isExpanded ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
                      </button>

                      <button
                        onClick={() => removeDocument(doc.id)}
                        className="p-1 rounded-full hover:bg-canvas text-ink-soft hover:text-rose-600"
                        title="Does not delete the document from the backend"
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>
                  </div>

                  {/* Expanded Sanitized Details */}
                  {isExpanded && (
                    <div className="p-3 bg-canvas/60 rounded-xl text-[11px] font-mono space-y-1 text-ink-soft border border-line mt-2">
                      <div>Document ID: {doc.response.document_id}</div>
                      <div>Evidence Items: {doc.response.evidence_count}</div>
                      <div>Vector Chunks: {doc.response.chunks_count}</div>
                      <div>Duplicate: {doc.response.is_duplicate ? "Yes" : "No"}</div>
                      {doc.response.message && <div>Message: {doc.response.message}</div>}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Database Verified Documents in Active Workspace */}
      <div className="space-y-4 pt-4 border-t border-line">
        <div className="flex items-center justify-between">
          <div className="space-y-0.5">
            <div className="flex items-center gap-2">
              <Database size={15} className="text-ink" />
              <h3 className="text-base font-semibold text-ink">Indexed Documents in Active Scope</h3>
            </div>
            <p className="text-xs text-ink-soft">
              Verified records queried from <code className="font-mono">GET /api/v1/documents</code>
            </p>
          </div>

          <Button
            variant="ghost"
            onClick={fetchDbDocuments}
            loading={isLoadingDb}
            className="text-xs py-1.5 px-3 h-8"
            icon={<RotateCw size={12} />}
          >
            Refresh
          </Button>
        </div>

        {dbDocuments.length === 0 ? (
          <div className="p-6 rounded-3xl bg-surface border border-line text-center text-xs text-ink-soft">
            No indexed documents found for active scope ({workspaceId} / {companyId}).
          </div>
        ) : (
          <div className="bg-surface rounded-3xl border border-line divide-y divide-line overflow-hidden shadow-xs">
            {dbDocuments.map((doc) => (
              <div key={doc.document_id} className="p-4 flex items-center justify-between gap-4">
                <div className="min-w-0 space-y-0.5">
                  <p className="text-xs font-bold text-ink truncate">{doc.filename}</p>
                  <div className="flex items-center gap-3 text-[10px] font-mono text-ink-soft">
                    <span>ID: {doc.document_id.slice(0, 10)}…</span>
                    <span>Evidence: {doc.evidence_count}</span>
                    <span>Chunks: {doc.chunks_count}</span>
                  </div>
                </div>

                <Link
                  href={`/ask?prompt=${encodeURIComponent(`Summarize the contents of "${doc.filename}".`)}`}
                >
                  <Button
                    variant="outline"
                    className="text-xs py-1 px-3 h-8 bg-surface-pure"
                    icon={<ArrowUpRight size={12} />}
                  >
                    Query
                  </Button>
                </Link>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
