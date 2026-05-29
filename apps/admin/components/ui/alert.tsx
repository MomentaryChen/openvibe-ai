import type { ReactNode } from "react";

import { cn } from "@/lib/cn";
import type { AlertLevel } from "@/lib/format";

type AlertProps = {
  level?: AlertLevel;
  title?: string;
  children: ReactNode;
  action?: ReactNode;
};

const levelClass: Record<AlertLevel, string> = {
  error: "border-admin-danger/40 text-admin-danger",
  warning: "border-admin-warn/40 text-admin-warn",
  info: "border-admin-border text-admin-muted",
};

export function Alert({
  level = "info",
  title,
  children,
  action,
}: AlertProps): JSX.Element {
  return (
    <div
      className={cn(
        "flex flex-wrap items-start justify-between gap-3 rounded-md border px-4 py-3 text-sm",
        levelClass[level],
      )}
    >
      <div>
        {title ? <p className="font-medium text-white">{title}</p> : null}
        <p className={title ? "mt-1" : undefined}>{children}</p>
      </div>
      {action ? <div className="shrink-0">{action}</div> : null}
    </div>
  );
}
