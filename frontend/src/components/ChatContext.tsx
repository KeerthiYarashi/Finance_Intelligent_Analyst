"use client";

import React, { createContext, useContext, useState, useRef, useEffect } from "react";
import { ChatResponse } from "@/lib/types";

export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  isStreaming?: boolean;
  response?: ChatResponse;
}

interface ChatContextType {
  messages: Message[];
  setMessages: React.Dispatch<React.SetStateAction<Message[]>>;
  conversationId: string | null;
  setConversationId: (id: string | null) => void;
  isLoading: boolean;
  setIsLoading: (loading: boolean) => void;
  calculations: Array<{ id: string; calc: Record<string, any>; question: string; refs: any[] }>;
  addCalculation: (calc: Record<string, any>, question: string, refs: any[]) => void;
  clearChat: () => void;
}

const ChatContext = createContext<ChatContextType | undefined>(undefined);

export function ChatProvider({ children }: { children: React.ReactNode }) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [calculations, setCalculations] = useState<Array<{ id: string; calc: Record<string, any>; question: string; refs: any[] }>>([]);

  const addCalculation = (calc: Record<string, any>, question: string, refs: any[]) => {
    setCalculations((prev) => [
      ...prev,
      { id: Date.now().toString(), calc, question, refs },
    ]);
  };

  const clearChat = () => {
    setMessages([]);
    setConversationId(null);
    setIsLoading(false);
  };

  return (
    <ChatContext.Provider
      value={{
        messages,
        setMessages,
        conversationId,
        setConversationId,
        isLoading,
        setIsLoading,
        calculations,
        addCalculation,
        clearChat,
      }}
    >
      {children}
    </ChatContext.Provider>
  );
}

export function useChat() {
  const context = useContext(ChatContext);
  if (context === undefined) {
    throw new Error("useChat must be used within a ChatProvider");
  }
  return context;
}
