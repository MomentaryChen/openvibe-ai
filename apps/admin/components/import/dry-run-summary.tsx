import { Card } from "@/components/ui/card";

type DryRunSummaryProps = {
  data: Record<string, unknown>;
};

function sourceBlock(
  label: string,
  source: Record<string, unknown> | undefined,
): JSX.Element | null {
  if (!source) {
    return null;
  }
  const reachable: boolean = Boolean(source.reachable);
  return (
    <div className="rounded-lg border border-admin-border/60 bg-admin-surface/40 p-3">
      <p className="text-sm font-medium text-white">{label}</p>
      <dl className="mt-2 grid gap-2 text-sm">
        <div>
          <dt className="text-xs text-admin-muted">遠端可連線</dt>
          <dd className="text-white">{reachable ? "是" : "否"}</dd>
        </div>
        <div>
          <dt className="text-xs text-admin-muted">遠端原始筆數</dt>
          <dd className="text-white">{String(source.remote_record_count ?? "—")}</dd>
        </div>
        <div>
          <dt className="text-xs text-admin-muted">預計寫入</dt>
          <dd className="text-white">{String(source.would_insert ?? "—")}</dd>
        </div>
        <div>
          <dt className="text-xs text-admin-muted">資料來源 URL</dt>
          <dd className="break-all text-admin-accent">{String(source.url ?? "—")}</dd>
        </div>
        {source.error ? (
          <div>
            <dt className="text-xs text-admin-muted">錯誤</dt>
            <dd className="text-red-300">{String(source.error)}</dd>
          </div>
        ) : null}
      </dl>
    </div>
  );
}

export function DryRunSummary({ data }: DryRunSummaryProps): JSX.Element {
  const sources = data.sources as Record<string, Record<string, unknown>> | undefined;
  const byType = data.would_insert_by_type as Record<string, number> | undefined;

  return (
    <Card title="Dry-run 預覽結果" description="尚未寫入資料庫">
      <dl className="grid gap-3 sm:grid-cols-2">
        <div>
          <dt className="text-xs text-admin-muted">遠端可連線</dt>
          <dd className="text-white">
            {data.remote_reachable ? "是" : "否"}
          </dd>
        </div>
        <div>
          <dt className="text-xs text-admin-muted">遠端原始筆數（合計）</dt>
          <dd className="text-white">{String(data.remote_record_count ?? "—")}</dd>
        </div>
        <div>
          <dt className="text-xs text-admin-muted">預計寫入 POI（合計）</dt>
          <dd className="text-white">{String(data.would_insert ?? "—")}</dd>
        </div>
        <div>
          <dt className="text-xs text-admin-muted">目前 DB POI</dt>
          <dd className="text-white">{String(data.current_poi_count ?? "—")}</dd>
        </div>
        {byType ? (
          <>
            <div>
              <dt className="text-xs text-admin-muted">預計 EATS</dt>
              <dd className="text-white">{String(byType.EATS ?? "—")}</dd>
            </div>
            <div>
              <dt className="text-xs text-admin-muted">預計 ENTERTAINMENT</dt>
              <dd className="text-white">{String(byType.ENTERTAINMENT ?? "—")}</dd>
            </div>
          </>
        ) : null}
        <div className="sm:col-span-2">
          <dt className="text-xs text-admin-muted">EATS 資料來源 URL</dt>
          <dd className="break-all text-sm text-admin-accent">
            {String(data.url ?? "—")}
          </dd>
        </div>
      </dl>
      {sources ? (
        <div className="mt-4 grid gap-3 lg:grid-cols-2">
          {sourceBlock("EATS", sources.eats)}
          {sourceBlock("ENTERTAINMENT", sources.entertainment)}
        </div>
      ) : null}
    </Card>
  );
}
