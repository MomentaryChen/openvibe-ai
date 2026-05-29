"use client";

import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import type { HealthCheck } from "@/lib/types";

type HealthSummaryProps = {
  health: HealthCheck;
};

export function HealthSummary({ health }: HealthSummaryProps): JSX.Element {
  const [open, setOpen] = useState(false);

  return (
    <div className="rounded-lg border border-admin-border bg-admin-panel">
      <button
        type="button"
        className="flex w-full items-center justify-between px-4 py-3 text-left"
        onClick={() => setOpen((v) => !v)}
      >
        <span className="font-medium text-white">健康檢查</span>
        <span className="flex gap-2">
          <Badge tone={health.database_ok ? "success" : "danger"}>DB</Badge>
          <Badge tone={health.line_bot_ok ? "success" : "warning"}>LINE</Badge>
        </span>
      </button>
      {open ? (
        <ul className="border-t border-admin-border px-4 py-3 text-sm text-admin-muted">
          <li>資料庫：{health.database_ok ? "正常" : health.database_error}</li>
          <li>LINE Bot：{health.line_bot_ok ? "正常" : health.line_bot_error}</li>
        </ul>
      ) : null}
    </div>
  );
}
