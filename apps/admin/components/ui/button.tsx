import type { ButtonHTMLAttributes, ReactNode } from "react";

import { cn } from "@/lib/cn";

type ButtonVariant = "primary" | "secondary" | "danger" | "ghost";

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant;
  loading?: boolean;
  children: ReactNode;
};

const variantClass: Record<ButtonVariant, string> = {
  primary: "bg-admin-accent text-slate-900 hover:bg-sky-300",
  secondary: "border border-admin-border bg-admin-panel text-white hover:bg-white/5",
  danger: "border border-admin-danger/50 text-admin-danger hover:bg-admin-danger/10",
  ghost: "text-admin-muted hover:bg-white/5 hover:text-white",
};

export function Button({
  variant = "primary",
  loading = false,
  className,
  disabled,
  children,
  ...props
}: ButtonProps): JSX.Element {
  return (
    <button
      type="button"
      className={cn(
        "inline-flex items-center justify-center rounded-md px-4 py-2 text-sm font-medium transition disabled:opacity-50",
        variantClass[variant],
        className,
      )}
      disabled={disabled || loading}
      {...props}
    >
      {loading ? "處理中…" : children}
    </button>
  );
}
