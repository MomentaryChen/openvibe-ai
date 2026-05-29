"use client";

import { useSearchParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { Alert } from "@/components/ui/alert";
import { AdminShell } from "@/components/layout/admin-shell";
import { PageHeader } from "@/components/layout/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { Input } from "@/components/ui/input";
import { Tabs } from "@/components/ui/tabs";
import { useToast } from "@/components/ui/toast-provider";
import { PageSuspense } from "@/components/ui/page-suspense";
import { RequireAuth } from "@/components/require-auth";
import { adminApi } from "@/lib/api-client";
import { formatUnixTime, truncateText } from "@/lib/format";
import { labels } from "@/lib/labels.zh";

type SemanticEntry = {
  user_vibe: string;
  latitude: number;
  longitude: number;
  category: string;
  recommendation_count: number;
};

type LineEntry = {
  user_id_masked: string;
  latitude: number;
  longitude: number;
  updated_at: number;
  is_expired: boolean;
};

function CachePageContent(): JSX.Element {
  const router = useRouter();
  const searchParams = useSearchParams();
  const tab: string = searchParams.get("tab") ?? "semantic";
  const toast = useToast();

  const [semanticItems, setSemanticItems] = useState<SemanticEntry[]>([]);
  const [semanticStats, setSemanticStats] = useState<Record<string, unknown>>({});
  const [lineItems, setLineItems] = useState<LineEntry[]>([]);
  const [lineTtl, setLineTtl] = useState(0);
  const [keyword, setKeyword] = useState("");
  const [suffix, setSuffix] = useState("");
  const [clearOpen, setClearOpen] = useState(false);

  const loadSemantic = useCallback(async (): Promise<void> => {
    const data = await adminApi.listSemanticCache();
    setSemanticStats(data.stats);
    setSemanticItems(data.items as SemanticEntry[]);
  }, []);

  const loadLine = useCallback(async (): Promise<void> => {
    const data = await adminApi.listLineCache(true);
    setLineItems((data.items as LineEntry[]) ?? []);
    setLineTtl(Number(data.ttl_seconds ?? 0));
  }, []);

  useEffect(() => {
    if (tab === "line") {
      void loadLine();
    } else {
      void loadSemantic();
    }
  }, [tab, loadLine, loadSemantic]);

  function setTab(next: string): void {
    router.push(`/cache?tab=${next}`);
  }

  const semanticTab = (
    <div className="space-y-4">
      <p className="text-sm text-admin-muted">
        條目 {String(semanticStats.entry_count ?? 0)} · 檔案{" "}
        {String(semanticStats.file_size_bytes ?? 0)} bytes
      </p>
      <div className="flex flex-wrap gap-2">
        <Input
          label="依 vibe 關鍵字刪除"
          value={keyword}
          onChange={(e) => setKeyword(e.target.value)}
          className="max-w-xs"
        />
        <Button
          variant="secondary"
          onClick={async () => {
            const r = await adminApi.deleteSemanticCache({ keyword });
            toast.success(`已刪除 ${r.removed} 筆`);
            await loadSemantic();
          }}
        >
          刪除符合項目
        </Button>
      </div>
      <div className="overflow-x-auto rounded-lg border border-admin-border">
        <table className="min-w-full text-sm">
          <thead className="bg-admin-panel text-admin-muted">
            <tr>
              <th className="px-3 py-2">Vibe</th>
              <th className="px-3 py-2">類別</th>
              <th className="px-3 py-2">座標</th>
              <th className="px-3 py-2">推薦數</th>
            </tr>
          </thead>
          <tbody>
            {semanticItems.map((item, index) => (
              <tr key={index} className="border-t border-admin-border">
                <td className="px-3 py-2">{truncateText(item.user_vibe, 48)}</td>
                <td className="px-3 py-2">{item.category}</td>
                <td className="px-3 py-2 text-admin-muted">
                  {item.latitude.toFixed(4)}, {item.longitude.toFixed(4)}
                </td>
                <td className="px-3 py-2">{item.recommendation_count}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Card title="危險區域" className="border-admin-danger/30">
        <Button variant="danger" onClick={() => setClearOpen(true)}>
          {labels.actions.clearAll}
        </Button>
      </Card>
      <ConfirmDialog
        open={clearOpen}
        onClose={() => setClearOpen(false)}
        onConfirm={async () => {
          const r = await adminApi.deleteSemanticCache({ clear_all: true });
          toast.success(`已清空 ${r.removed} 筆`);
          setClearOpen(false);
          await loadSemantic();
        }}
        title="清空語意快取"
        description="將刪除所有語意快取項目，無法復原。"
        confirmWord="CLEAR"
        danger
      />
    </div>
  );

  const lineTab = (
    <div className="space-y-4">
      <Alert level="info" title="LINE 續攤場景">
        {`使用者分享位置後 2 小時內，僅傳文字也可沿用座標推薦。TTL：${lineTtl} 秒。`}
      </Alert>
      <div className="flex flex-wrap gap-2">
        <Button
          variant="primary"
          onClick={async () => {
            const r = await adminApi.purgeLineCache();
            toast.success(`已清除 ${r.removed} 筆過期資料`);
            await loadLine();
          }}
        >
          {labels.actions.purgeExpired}
        </Button>
        <Input
          label="使用者 ID 後四碼"
          value={suffix}
          onChange={(e) => setSuffix(e.target.value)}
          className="max-w-xs"
        />
        <Button
          variant="danger"
          onClick={async () => {
            const r = await adminApi.deleteLineCacheUser(suffix);
            toast.success(`已刪除 ${r.removed} 筆`);
            await loadLine();
          }}
        >
          依後綴刪除
        </Button>
      </div>
      <table className="min-w-full text-sm">
        <thead className="text-admin-muted">
          <tr>
            <th className="px-3 py-2">使用者</th>
            <th className="px-3 py-2">座標</th>
            <th className="px-3 py-2">更新時間</th>
            <th className="px-3 py-2">狀態</th>
          </tr>
        </thead>
        <tbody>
          {lineItems.map((item) => (
            <tr key={`${item.user_id_masked}-${item.updated_at}`} className="border-t border-admin-border">
              <td className="px-3 py-2">{item.user_id_masked}</td>
              <td className="px-3 py-2 text-admin-muted">
                {item.latitude.toFixed(4)}, {item.longitude.toFixed(4)}
              </td>
              <td className="px-3 py-2">{formatUnixTime(item.updated_at)}</td>
              <td className="px-3 py-2">
                <Badge tone={item.is_expired ? "neutral" : "success"}>
                  {item.is_expired ? "已過期" : "有效"}
                </Badge>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );

  return (
    <RequireAuth>
      <AdminShell pageTitle={labels.nav.cache}>
        <PageHeader title={labels.nav.cache} description="管理語意推薦快取與 LINE 位置快取。" />
        <Tabs
          activeId={tab}
          onChange={setTab}
          tabs={[
            { id: "semantic", label: "語意快取", content: semanticTab },
            { id: "line", label: "LINE 位置", content: lineTab },
          ]}
        />
      </AdminShell>
    </RequireAuth>
  );
}

export default function CachePage(): JSX.Element {
  return (
    <PageSuspense>
      <CachePageContent />
    </PageSuspense>
  );
}
