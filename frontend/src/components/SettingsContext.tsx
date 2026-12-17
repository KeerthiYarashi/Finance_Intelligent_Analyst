"use client";

import React, { createContext, useContext, useState, useEffect } from "react";

interface Settings {
  workspaceId: string;
  companyId: string;
}

interface SettingsContextType {
  workspaceId: string;
  companyId: string;
  setWorkspaceId: (id: string) => void;
  setCompanyId: (id: string) => void;
  setSettings: (settings: Settings) => void;
  isLoaded: boolean;
  clearScope: () => void;
}

const SettingsContext = createContext<SettingsContextType | undefined>(undefined);

export function SettingsProvider({ children }: { children: React.ReactNode }) {
  const [workspaceId, setWorkspaceIdState] = useState<string>("");
  const [companyId, setCompanyIdState] = useState<string>("");
  const [isLoaded, setIsLoaded] = useState(false);

  useEffect(() => {
    try {
      const storedWorkspace = sessionStorage.getItem("workspace_id");
      const storedCompany = sessionStorage.getItem("company_id");

      if (storedWorkspace) {
        setWorkspaceIdState(storedWorkspace);
      } else if (process.env.NEXT_PUBLIC_DEMO_WORKSPACE_ID) {
        setWorkspaceIdState(process.env.NEXT_PUBLIC_DEMO_WORKSPACE_ID);
      } else {
        setWorkspaceIdState("workspace_default");
      }

      if (storedCompany) {
        // Auto-migrate legacy 'msft' ticker scope to canonical 'microsoft' partition
        if (storedCompany.toLowerCase() === "msft") {
          setCompanyIdState("microsoft");
          sessionStorage.setItem("company_id", "microsoft");
        } else {
          setCompanyIdState(storedCompany);
        }
      } else if (process.env.NEXT_PUBLIC_DEMO_COMPANY_ID) {
        setCompanyIdState(process.env.NEXT_PUBLIC_DEMO_COMPANY_ID);
      } else {
        setCompanyIdState("microsoft");
      }
    } catch {
      // In SSR or restricted storage environments
      setWorkspaceIdState("workspace_default");
      setCompanyIdState("microsoft");
    } finally {
      setIsLoaded(true);
    }
  }, []);

  const setWorkspaceId = (id: string) => {
    setWorkspaceIdState(id);
    try {
      if (id) sessionStorage.setItem("workspace_id", id);
      else sessionStorage.removeItem("workspace_id");
    } catch {}
  };

  const setCompanyId = (id: string) => {
    setCompanyIdState(id);
    try {
      if (id) sessionStorage.setItem("company_id", id);
      else sessionStorage.removeItem("company_id");
    } catch {}
  };

  const setSettings = (settings: Settings) => {
    setWorkspaceId(settings.workspaceId);
    setCompanyId(settings.companyId);
  };

  const clearScope = () => {
    setWorkspaceIdState("");
    setCompanyIdState("");
    try {
      sessionStorage.removeItem("workspace_id");
      sessionStorage.removeItem("company_id");
    } catch {}
  };

  return (
    <SettingsContext.Provider
      value={{
        workspaceId,
        companyId,
        setWorkspaceId,
        setCompanyId,
        setSettings,
        isLoaded,
        clearScope,
      }}
    >
      {children}
    </SettingsContext.Provider>
  );
}

export function useSettings() {
  const context = useContext(SettingsContext);
  if (context === undefined) {
    throw new Error("useSettings must be used within a SettingsProvider");
  }
  return context;
}

// Alias for WorkspaceProvider
export const WorkspaceProvider = SettingsProvider;
export const useWorkspace = useSettings;
