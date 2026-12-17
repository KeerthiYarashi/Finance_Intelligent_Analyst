"use client";

import React from "react";
import { Loader2 } from "lucide-react";

export type ButtonVariant = "primary-lime" | "dark" | "outline" | "ghost" | "icon";

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  loading?: boolean;
  disabledReason?: string;
  icon?: React.ReactNode;
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  (
    {
      children,
      variant = "outline",
      loading = false,
      disabled = false,
      disabledReason,
      icon,
      className = "",
      ...props
    },
    ref
  ) => {
    const isDisabled = disabled || loading;

    const baseStyles =
      "inline-flex items-center justify-center font-medium transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ink focus-visible:ring-offset-2 disabled:opacity-50 disabled:pointer-events-none disabled:cursor-not-allowed select-none";

    const variantStyles: Record<ButtonVariant, string> = {
      "primary-lime":
        "rounded-full bg-lime text-ink border border-ink px-5 py-2.5 text-sm font-semibold shadow-xs hover:-translate-y-px hover:shadow-sm active:translate-y-0",
      dark:
        "rounded-full bg-ink text-white border border-ink px-5 py-2.5 text-sm font-semibold hover:bg-ink/90 active:translate-y-0",
      outline:
        "rounded-full bg-surface-pure border border-ink text-ink px-5 py-2.5 text-sm font-medium hover:bg-black/5 active:translate-y-0",
      ghost:
        "rounded-full bg-transparent text-ink hover:bg-black/5 px-4 py-2 text-sm font-medium",
      icon:
        "rounded-full p-2 text-ink hover:bg-black/5 inline-flex items-center justify-center",
    };

    const buttonElement = (
      <button
        ref={ref}
        disabled={isDisabled}
        aria-busy={loading}
        title={disabledReason && isDisabled ? disabledReason : undefined}
        className={`${baseStyles} ${variantStyles[variant]} ${className}`}
        {...props}
      >
        {loading ? (
          <>
            <Loader2 className="w-4 h-4 mr-2 animate-spin text-current" />
            <span>{children}</span>
          </>
        ) : (
          <>
            {icon && <span className={children ? "mr-2 inline-flex" : ""}>{icon}</span>}
            {children}
          </>
        )}
      </button>
    );

    return buttonElement;
  }
);

Button.displayName = "Button";
