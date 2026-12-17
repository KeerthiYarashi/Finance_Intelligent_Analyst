"use client";

import React from "react";

interface CardProps extends React.HTMLAttributes<HTMLDivElement> {
  children: React.ReactNode;
  className?: string;
}

export function Card({ children, className = "", ...props }: CardProps) {
  return (
    <div
      className={`min-w-0 bg-surface rounded-2xl border border-line shadow-[0_2px_8px_rgba(17,17,17,0.03)] p-5 sm:p-6 transition-all duration-150 ${className}`}
      {...props}
    >
      {children}
    </div>
  );
}

export function HighlightCard({ children, className = "", ...props }: CardProps) {
  return (
    <div
      className={`min-w-0 bg-lime-tint rounded-2xl border border-lime shadow-[0_2px_8px_rgba(17,17,17,0.03)] p-5 sm:p-6 transition-all duration-150 ${className}`}
      {...props}
    >
      {children}
    </div>
  );
}
