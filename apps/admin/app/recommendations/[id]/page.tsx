"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { LogResultList } from "@/components/recommendations/log-result-list";
import { AdminShell } from "@/components/layout/admin-shell";
import { PageHeader } from "@/components/layout/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { JsonPanel } from "@/components/ui/json-panel";
import { RequireAuth } from "@/components/require-auth";
import { adminApi } from "@/lib/api-client";
import { formatUnixTime } from "@/lib/format";
import { labels } from "@/lib/labels.zh";
import type { RecommendationLog } from "@/lib/types";

function statusTone(status: string): "success" | "warning" | "danger" | "neutral" {
  if (status === "success") {
    return "success";
  }
  if (status === "cached") {
    return "warning";
  }
  if (status === "failed") {
    return "danger";
  }
  return "neutral";
}

export default function RecommendationDetailPage(): JSX.Element {
  const params = useParams();
  const logId: number = Number(params.id);
  const [log, setLog] = useState<RecommendationLog | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (Number.isNaN(logId)) {
      return;
    }
    void adminApi
      .getRecommendationLog(logId)
      .then((row) => setLog(row as RecommendationLog))
      .catch((err) => setError(err instanceof Error ? err.message : "載入失敗"));
  }, [logId]);

  const recommendations = useMemo(() => {
    if (!log?.recommendations_json) {
      return [];
    }
    try {
      return JSON.parse(log.recommendations_json) as Array<{
        name: string;
        type: string;
        confidence_score: number;
        reason?: string;
      }>;
    } catch {
      return [];
    }
  }, [log?.recommendations_json]);

  const detailPayload = useMemo(() => {
    if (!log) {
      return null;
    }
    return {
      ...log,
      recommendations,
    };
  }, [log, recommendations]);

  return (
    <RequireAuth>
      <AdminShell pageTitle={`推薦紀錄 #${logId}`}>
        <PageHeader
          title={`推薦紀錄 #${logId}`}
          description={log ? formatUnixTime(log.created_at) : ""}
          actions={
            <Link href="/recommendations">
              <Button variant="secondary">返回列表</Button>
            </Link>
          }
        />

        {error ? <p className="text-admin-danger">{error}</p> : null}
        {!log && !error ? <p className="text-admin-muted">載入中…</p> : null}

        {log ? (
          <div className="space-y-4">
            <Card title="請求摘要">
              <div className="grid gap-2 text-sm sm:grid-cols-2">
                <p>
                  <span className="text-admin-muted">狀態：</span>{" "}
                  <Badge tone={statusTone(log.status)}>{log.status}</Badge>
                </p>
                <p>
                  <span className="text-admin-muted">來源：</span> {log.source}
                </p>
                <p>
                  <span className="text-admin-muted">類別：</span> {log.category}
                </p>
                <p>
                  <span className="text-admin-muted">天氣：</span>{" "}
                  {log.weather ?? "—"}
                </p>
                <p>
                  <span className="text-admin-muted">座標：</span> {log.latitude},{" "}
                  {log.longitude}
                </p>
                <p>
                  <span className="text-admin-muted">Provider：</span>{" "}
                  {log.provider_used ?? log.provider_requested}
                </p>
                <p>
                  <span className="text-admin-muted">快取：</span>{" "}
                  {log.cached ? "是" : "否"}
                </p>
                <p>
                  <span className="text-admin-muted">耗時：</span>{" "}
                  {log.execution_time_ms != null ? `${log.execution_time_ms} ms` : "—"}
                </p>
              </div>
              <p className="mt-3 text-sm">
                <span className="text-admin-muted">情境：</span> {log.mood_vibe}
              </p>
              {log.error_message ? (
                <p className="mt-2 text-sm text-admin-danger">{log.error_message}</p>
              ) : null}
            </Card>

            <Card title="推薦結果">
              <LogResultList items={recommendations} />
            </Card>

            {detailPayload ? (
              <JsonPanel title="工程師檢視" data={detailPayload} />
            ) : null}
          </div>
        ) : null}
      </AdminShell>
    </RequireAuth>
  );
}
