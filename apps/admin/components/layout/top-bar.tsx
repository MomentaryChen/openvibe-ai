"use client";

import { Button } from "@/components/ui/button";
import { labels } from "@/lib/labels.zh";

type TopBarProps = {
  title: string;
  backendOk: boolean | null;
  onRefresh?: () => void;
  refreshing?: boolean;
};

export function TopBar({
  title,
  backendOk,
  onRefresh,
  refreshing = false,
}: TopBarProps): JSX.Element {
  return (
    <header className="mb-6 flex flex-wrap items-center justify-between gap-3 border-b border-admin-border pb-4">
      <div className="flex items-center gap-3">
        <h2 className="text-lg font-semibold text-white lg:hidden">{title}</h2>
        <span
          className="inline-flex items-center gap-2 rounded-full border border-admin-border px-3 py-1 text-xs text-admin-muted"
          title="後端連線狀態"
        >
          <span
            className={`h-2 w-2 rounded-full ${
              backendOk === null
                ? "bg-admin-muted"
                : backendOk
                  ? "bg-admin-success"
                  : "bg-admin-danger"
            }`}
          />
          {backendOk === null
            ? "檢查中"
            : backendOk
              ? "後端已連線"
              : "後端異常"}
        </span>
      </div>
      {onRefresh ? (
        <Button variant="secondary" loading={refreshing} onClick={onRefresh}>
          {labels.actions.refresh}
        </Button>
      ) : null}
    </header>
  );
}
