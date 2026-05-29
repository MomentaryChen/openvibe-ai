import { Card } from "@/components/ui/card";
import { JsonPanel } from "@/components/ui/json-panel";

type RecommendResultProps = {
  result: Record<string, unknown>;
};

export function RecommendResult({ result }: RecommendResultProps): JSX.Element {
  const debug = (result.debug ?? {}) as Record<string, unknown>;
  const response = (result.response ?? {}) as Record<string, unknown>;
  const recommendations = (response.recommendations ?? []) as Array<Record<string, unknown>>;

  return (
    <div className="mt-6 space-y-4">
      <Card title="除錯摘要">
        <dl className="grid gap-2 text-sm sm:grid-cols-2">
          <div>
            <dt className="text-admin-muted">候選池大小</dt>
            <dd>{String(debug.candidate_pool_size ?? "—")}</dd>
          </div>
          <div>
            <dt className="text-admin-muted">搜尋半徑 (km)</dt>
            <dd>{String(debug.search_radius_km ?? "—")}</dd>
          </div>
          <div>
            <dt className="text-admin-muted">使用 Provider</dt>
            <dd>{String(debug.provider_used ?? "—")}</dd>
          </div>
          <div>
            <dt className="text-admin-muted">快取命中</dt>
            <dd>{response.cached ? "是" : "否"}</dd>
          </div>
        </dl>
      </Card>

      {recommendations.length > 0 ? (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {recommendations.map((item, index) => (
            <Card key={index} title={String(item.name ?? "—")}>
              <p className="text-sm text-admin-muted">{String(item.reason ?? "")}</p>
              <p className="mt-2 text-xs text-admin-accent">
                信心 {String(item.confidence_score ?? "")}
              </p>
            </Card>
          ))}
        </div>
      ) : null}

      <JsonPanel data={result} />
    </div>
  );
}
