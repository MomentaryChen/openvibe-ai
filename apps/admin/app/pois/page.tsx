"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { FormEvent, useCallback, useEffect, useState } from "react";

import { AdminShell } from "@/components/layout/admin-shell";
import { PageHeader } from "@/components/layout/page-header";
import { PoiDrawer } from "@/components/pois/poi-drawer";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Pagination } from "@/components/ui/pagination";
import { PageSuspense } from "@/components/ui/page-suspense";
import { RequireAuth } from "@/components/require-auth";
import { adminApi } from "@/lib/api-client";
import { truncateText } from "@/lib/format";
import { labels } from "@/lib/labels.zh";

type PoiRow = {
  id: number;
  name: string;
  type: string;
  latitude: number;
  longitude: number;
  vibe_tags: string[];
};

function PoisPageContent(): JSX.Element {
  const searchParams = useSearchParams();
  const [items, setItems] = useState<PoiRow[]>([]);
  const [total, setTotal] = useState(0);
  const [keyword, setKeyword] = useState("");
  const [type, setType] = useState(searchParams.get("type") ?? "");
  const [page, setPage] = useState(1);
  const [error, setError] = useState("");
  const [drawerId, setDrawerId] = useState<number | null>(null);
  const pageSize = 20;

  const load = useCallback(
    async (nextPage = page): Promise<void> => {
      const params = new URLSearchParams({
        page: String(nextPage),
        page_size: String(pageSize),
      });
      if (keyword) {
        params.set("keyword", keyword);
      }
      if (type) {
        params.set("type", type);
      }
      const data = await adminApi.listPois(params.toString());
      setItems(data.items as PoiRow[]);
      setTotal(data.total);
      setPage(nextPage);
    },
    [keyword, type, page],
  );

  useEffect(() => {
    void load(1).catch((err) =>
      setError(err instanceof Error ? err.message : "載入失敗"),
    );
  }, []);

  function handleSearch(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    void load(1);
  }

  return (
    <RequireAuth>
      <AdminShell pageTitle={labels.nav.pois}>
        <PageHeader
          title={labels.nav.pois}
          description="瀏覽與維護推薦候選 POI。"
          actions={
            <Link href="/pois/new">
              <Button variant="primary">新增 POI</Button>
            </Link>
          }
        />

        <form onSubmit={handleSearch} className="mb-4 flex flex-wrap gap-3">
          <Input
            label="搜尋"
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            placeholder="名稱或描述"
            className="min-w-[200px]"
          />
          <label className="text-sm text-admin-muted">
            類型
            <select
              value={type}
              onChange={(e) => setType(e.target.value)}
              className="mt-1 block rounded-md border border-admin-border bg-admin-bg px-3 py-2 text-white"
            >
              <option value="">全部</option>
              <option value="EATS">EATS</option>
              <option value="ENTERTAINMENT">ENTERTAINMENT</option>
            </select>
          </label>
          <Button type="submit" variant="secondary" className="self-end">
            搜尋
          </Button>
        </form>

        {error ? <p className="text-admin-danger">{error}</p> : null}

        {items.length === 0 ? (
          <EmptyState
            title="尚無 POI"
            description="請先執行開放資料同步或手動新增。"
            action={
              <Link href="/import">
                <Button variant="primary">{labels.nav.import}</Button>
              </Link>
            }
          />
        ) : (
          <>
            <div className="overflow-x-auto rounded-lg border border-admin-border">
              <table className="min-w-full text-sm">
                <thead className="bg-admin-panel text-admin-muted">
                  <tr>
                    <th className="px-3 py-2">ID</th>
                    <th className="px-3 py-2">名稱</th>
                    <th className="px-3 py-2">類型</th>
                    <th className="px-3 py-2">座標</th>
                    <th className="px-3 py-2">標籤</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((poi) => (
                    <tr key={poi.id} className="border-t border-admin-border">
                      <td className="px-3 py-2">{poi.id}</td>
                      <td className="px-3 py-2">
                        <button
                          type="button"
                          className="text-admin-accent hover:underline"
                          onClick={() => setDrawerId(poi.id)}
                        >
                          {poi.name}
                        </button>
                      </td>
                      <td className="px-3 py-2">{poi.type}</td>
                      <td className="px-3 py-2 text-admin-muted">
                        {poi.latitude.toFixed(4)}, {poi.longitude.toFixed(4)}
                      </td>
                      <td className="px-3 py-2 text-admin-muted">
                        {truncateText((poi.vibe_tags ?? []).join(", "), 32)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="mt-4">
              <Pagination
                page={page}
                pageSize={pageSize}
                total={total}
                onPageChange={(p) => void load(p)}
              />
            </div>
          </>
        )}

        <PoiDrawer poiId={drawerId} onClose={() => setDrawerId(null)} />
      </AdminShell>
    </RequireAuth>
  );
}

export default function PoisPage(): JSX.Element {
  return (
    <PageSuspense>
      <PoisPageContent />
    </PageSuspense>
  );
}
