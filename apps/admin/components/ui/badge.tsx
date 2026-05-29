import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

type BadgeTone = "success" | "warning" | "danger" | "neutral";

type BadgeProps = {
  tone?: BadgeTone;
  children: ReactNode;
};

const toneClass: Record<BadgeTone, string> = {
  success: "border-emerald-500/40 bg-emerald-500/10 text-emerald-300",
  warning: "border-admin-warn/40 bg-admin-warn/10 text-admin-warn",
  danger: "border-admin-danger/40 bg-admin-danger/10 text-admin-danger",
  neutral: "border-admin-border bg-admin-panel text-admin-muted",
};

export function Badge({ tone = "neutral", children }: BadgeProps): JSX.Element {
  return (
    <span
      className={cn(
        "inline-flex rounded-full border px-2.5 py-0.5 text-xs font-medium",
        toneClass[tone],
      )}
    >
      {children}
    </span>
  );
}
