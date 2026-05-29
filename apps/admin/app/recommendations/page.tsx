"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { AdminShell } from "@/components/layout/admin-shell";
import { PageHeader } from "@/components/layout/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Pagination } from "@/components/ui/pagination";
import { RequireAuth } from "@/components/require-auth";
import { adminApi } from "@/lib/api-client";
import { formatUnixTime, truncateText } from "@/lib/format";
import { labels } from "@/lib/labels.zh";
import type { RecommendationLog } from "@/lib/types";

const PAGE_SIZE = 20;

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

function statusLabel(status: string): string {
  if (status === "success") {
    return "成功";
  }
  if (status === "cached") {
    return "快取";
  }
  if (status === "failed") {
    return "失敗";
  }
  return status;
}

function sourceLabel(source: string): string {
  if (source === "web") {
    return "Web";
  }
  if (source === "line") {
    return "LINE";
  }
  if (source === "admin_debug") {
    return "Admin 除錯";
  }
  return "API";
}

export default function RecommendationsPage(): JSX.Element {
  const [items, setItems] = useState<RecommendationLog[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState("");
  const [category, setCategory] = useState("");
  const [source, setSource] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const load = useCallback(async (): Promise<void> => {
    setLoading(true);
    setError("");
    const params = new URLSearchParams({
      limit: String(PAGE_SIZE),
      offset: String((page - 1) * PAGE_SIZE),
    });
    if (status) {
      params.set("status", status);
    }
    if (category) {
      params.set("category", category);
    }
    if (source) {
      params.set("source", source);
    }
    try {
      const data = await adminApi.listRecommendationLogs(params.toString());
      setItems(data.items as RecommendationLog[]);
      setTotal(data.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "載入失敗");
    } finally {
      setLoading(false);
    }
  }, [page, status, category, source]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <RequireAuth>
      <AdminShell
        pageTitle={labels.nav.recommendations}
        onRefresh={() => void load()}
        refreshing={loading}
      >
        <PageHeader
          title={labels.nav.recommendations}
          description="檢視 Web、LINE 與 Admin 除錯的所有推薦請求紀錄。"
        />

        <Card className="mb-4">
          <div className="flex flex-wrap gap-3">
            <label className="text-sm">
              <span className="text-admin-muted">狀態</span>
              <select
                value={status}
                onChange={(event) => {
                  setPage(1);
                  setStatus(event.target.value);
                }}
                className="mt-1 block rounded-md border border-admin-border bg-admin-bg px-3 py-2"
              >
                <option value="">全部</option>
                <option value="success">成功</option>
                <option value="cached">快取</option>
                <option value="failed">失敗</option>
              </select>
            </label>
            <label className="text-sm">
              <span className="text-admin-muted">類別</span>
              <select
                value={category}
                onChange={(event) => {
                  setPage(1);
                  setCategory(event.target.value);
                }}
                className="mt-1 block rounded-md border border-admin-border bg-admin-bg px-3 py-2"
              >
                <option value="">全部</option>
                <option value="EATS">EATS</option>
                <option value="ENTERTAINMENT">ENTERTAINMENT</option>
              </select>
            </label>
            <label className="text-sm">
              <span className="text-admin-muted">來源</span>
              <select
                value={source}
                onChange={(event) => {
                  setPage(1);
                  setSource(event.target.value);
                }}
                className="mt-1 block rounded-md border border-admin-border bg-admin-bg px-3 py-2"
              >
                <option value="">全部</option>
                <option value="web">Web</option>
                <option value="line">LINE</option>
                <option value="admin_debug">Admin 除錯</option>
                <option value="api">API</option>
              </select>
            </label>
            <Button
              variant="secondary"
              className="self-end"
              onClick={() => {
                setPage(1);
                setStatus("");
                setCategory("");
                setSource("");
              }}
            >
              清除篩選
            </Button>
          </div>
        </Card>

        {error ? <p className="mb-4 text-admin-danger">{error}</p> : null}
        {loading ? <p className="text-admin-muted">載入中…</p> : null}

        {!loading && items.length === 0 ? (
          <EmptyState title="尚無推薦紀錄" description="完成一次推薦後會出現在這裡。" />
        ) : null}

        {!loading && items.length > 0 ? (
          <>
            <div className="overflow-x-auto rounded-lg border border-admin-border">
              <table className="min-w-full text-left text-sm">
                <thead className="bg-admin-panel text-admin-muted">
                  <tr>
                    <th className="px-3 py-2">ID</th>
                    <th className="px-3 py-2">時間</th>
                    <th className="px-3 py-2">來源</th>
                    <th className="px-3 py-2">狀態</th>
                    <th className="px-3 py-2">類別</th>
                    <th className="px-3 py-2">情境</th>
                    <th className="px-3 py-2">筆數</th>
                    <th className="px-3 py-2">Provider</th>
                    <th className="px-3 py-2">耗時</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((row) => (
                    <tr key={row.id} className="border-t border-admin-border hover:bg-white/5">
                      <td className="px-3 py-2">
                        <Link
                          href={`/recommendations/${row.id}`}
                          className="text-admin-accent hover:underline"
                        >
                          {row.id}
                        </Link>
                      </td>
                      <td className="px-3 py-2 text-admin-muted">
                        {formatUnixTime(row.created_at)}
                      </td>
                      <td className="px-3 py-2">{sourceLabel(row.source)}</td>
                      <td className="px-3 py-2">
                        <Badge tone={statusTone(row.status)}>
                          {statusLabel(row.status)}
                        </Badge>
                      </td>
                      <td className="px-3 py-2">{row.category}</td>
                      <td className="max-w-xs px-3 py-2 text-admin-muted">
                        {truncateText(row.mood_vibe, 40)}
                      </td>
                      <td className="px-3 py-2">{row.item_count}</td>
                      <td className="px-3 py-2 text-admin-muted">
                        {row.provider_used ?? row.provider_requested}
                      </td>
                      <td className="px-3 py-2 text-admin-muted">
                        {row.execution_time_ms != null ? `${row.execution_time_ms} ms` : "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="mt-4">
              <Pagination
                page={page}
                pageSize={PAGE_SIZE}
                total={total}
                onPageChange={setPage}
              />
            </div>
          </>
        ) : null}
      </AdminShell>
    </RequireAuth>
  );
}
