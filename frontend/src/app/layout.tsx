import type { Metadata } from "next";
import { Montserrat } from "next/font/google";
import "./globals.css";
import "./workspace.css";

import { SettingsProvider } from "@/components/SettingsContext";
import { ChatProvider } from "@/components/ChatContext";
import { DocumentProvider } from "@/components/DocumentContext";
import { ToastProvider } from "@/components/ui/Toast";
import { PillNav } from "@/components/layout/PillNav";

const montserrat = Montserrat({
  subsets: ["latin"],
  weight: ["300", "400", "500", "600", "700"],
  variable: "--font-montserrat",
});

export const metadata: Metadata = {
  title: "Finance Intelligent Analyst · Autonomous Financial Research Platform",
  description: "Evidence-grounded financial intelligence and filings analysis platform",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={montserrat.variable}>
      <body className="bg-canvas text-ink min-h-screen relative overflow-x-hidden selection:bg-lime selection:text-ink">
        {/* Background Glows (Server rendered once) */}
        <div className="glow-pink" aria-hidden="true" />
        <div className="glow-lime" aria-hidden="true" />

        <ToastProvider>
          <SettingsProvider>
            <DocumentProvider>
              <ChatProvider>
                <div className="min-h-screen flex flex-col">
                  {/* Floating PillNav */}
                  <PillNav />

                  {/* Shared fluid workspace with consistent page gutters. */}
                  <main id="main-content" className="workspace-main flex-1 w-full min-w-0">
                    {children}
                  </main>
                </div>
              </ChatProvider>
            </DocumentProvider>
          </SettingsProvider>
        </ToastProvider>
      </body>
    </html>
  );
}
