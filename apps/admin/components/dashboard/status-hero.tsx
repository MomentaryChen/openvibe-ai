import { Badge } from "@/components/ui/badge";
import type { AdminStats } from "@/lib/types";

type StatusHeroProps = {
  stats: AdminStats;
};

function resolveStatus(stats: AdminStats): {
  label: string;
  tone: "success" | "warning" | "danger";
} {
  if (stats.overall_status === "ok") {
    return { label: "可推薦", tone: "success" };
  }
  if (stats.overall_status === "down") {
    return { label: "無法推薦", tone: "danger" };
  }
  if (stats.overall_status === "degraded") {
    return { label: "部分異常", tone: "warning" };
  }
  const hasError: boolean = stats.alerts.some((a) => a.level === "error");
  const hasWarning: boolean = stats.alerts.some((a) => a.level === "warning");
  if (hasError || !stats.any_provider_configured || stats.poi_total === 0) {
    return { label: "無法推薦", tone: "danger" };
  }
  if (hasWarning) {
    return { label: "部分異常", tone: "warning" };
  }
  return { label: "可推薦", tone: "success" };
}

export function StatusHero({ stats }: StatusHeroProps): JSX.Element {
  const status = resolveStatus(stats);

  return (
    <div className="rounded-xl border border-admin-border bg-gradient-to-br from-admin-panel to-admin-bg p-6">
      <p className="text-sm text-admin-muted">系統推薦狀態</p>
      <div className="mt-2 flex flex-wrap items-center gap-3">
        <h2 className="text-3xl font-bold text-white">{status.label}</h2>
        <Badge tone={status.tone === "success" ? "success" : status.tone === "warning" ? "warning" : "danger"}>
          POI {stats.poi_total}
        </Badge>
        {stats.import_job_running ? (
          <Badge tone="warning">同步進行中</Badge>
        ) : null}
      </div>
      <p className="mt-2 text-sm text-admin-muted">
        {stats.recommendation_ready
          ? "具備 POI 資料與至少一組 LLM 金鑰，可接受推薦請求。"
          : "請檢查下方警示並完成必要設定或資料同步。"}
      </p>
    </div>
  );
}
