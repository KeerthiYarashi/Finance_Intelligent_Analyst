"use client";

import React, { createContext, useContext, useState, useEffect } from "react";
import { DocumentUploadResponse } from "@/lib/types";

export interface SessionDocument {
  id: string;
  name: string;
  response: DocumentUploadResponse;
  uploadTime: string;
}

interface DocumentContextType {
  documents: SessionDocument[];
  addDocument: (name: string, response: DocumentUploadResponse) => void;
  removeDocument: (id: string) => void;
  clearDocuments: () => void;
}

const DocumentContext = createContext<DocumentContextType | undefined>(undefined);

export function DocumentProvider({ children }: { children: React.ReactNode }) {
  const [documents, setDocuments] = useState<SessionDocument[]>([]);

  const addDocument = (name: string, response: DocumentUploadResponse) => {
    const newDoc: SessionDocument = {
      id: response.document_id || `doc_${Date.now()}`,
      name,
      response,
      uploadTime: new Date().toISOString(),
    };

    setDocuments((prev) => {
      const filtered = prev.filter((d) => d.id !== newDoc.id);
      return [newDoc, ...filtered];
    });
  };

  const removeDocument = (id: string) => {
    setDocuments((prev) => prev.filter((d) => d.id !== id));
  };

  const clearDocuments = () => {
    setDocuments([]);
  };

  return (
    <DocumentContext.Provider
      value={{
        documents,
        addDocument,
        removeDocument,
        clearDocuments,
      }}
    >
      {children}
    </DocumentContext.Provider>
  );
}

export function useDocuments() {
  const context = useContext(DocumentContext);
  if (context === undefined) {
    throw new Error("useDocuments must be used within a DocumentProvider");
  }
  return context;
}
