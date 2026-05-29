"use client";

import { useCallback, useState } from "react";

import { AdminShell } from "@/components/layout/admin-shell";
import { PageHeader } from "@/components/layout/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { useToast } from "@/components/ui/toast-provider";
import { ThirdPartyLimitsForm } from "@/components/settings/third-party-limits-form";
import { RequireAuth } from "@/components/require-auth";
import { adminApi } from "@/lib/api-client";
import { useAdminQuery } from "@/lib/hooks/use-admin-query";
import { labels } from "@/lib/labels.zh";

type ProviderResult = {
  provider: string;
  configured: boolean;
  ok: boolean;
  error?: string;
};

export default function SettingsPage(): JSX.Element {
  const toast = useToast();
  const [providerResults, setProviderResults] = useState<ProviderResult[] | null>(null);

  const load = useCallback(async () => {
    const [config, line, ent] = await Promise.all([
      adminApi.getConfig(),
      adminApi.lineBotInfo(),
      adminApi.entertainmentStatus(),
    ]);
    return { config, line, ent };
  }, []);

  const { data, loading, error } = useAdminQuery(load, []);

  async function copyWebhook(): Promise<void> {
    const url = String(data?.line.suggested_webhook_url ?? "");
    await navigator.clipboard.writeText(url);
    toast.success("已複製 Webhook 說明");
  }

  async function testProviders(): Promise<void> {
    const res = await adminApi.testProviders();
    setProviderResults(res.results as ProviderResult[]);
  }

  const config = data?.config as Record<string, string> | undefined;

  return (
    <RequireAuth>
      <AdminShell pageTitle={labels.nav.settings}>
        <PageHeader
          title={labels.nav.settings}
          description="唯讀檢視環境設定與維運提示（敏感值已遮罩）。"
          actions={
            <Button variant="secondary" onClick={() => void testProviders()}>
              {labels.actions.testLlm}
            </Button>
          }
        />

        {loading ? <p className="text-admin-muted">載入中…</p> : null}
        {error ? <p className="text-admin-danger">{error}</p> : null}

        <ThirdPartyLimitsForm />

        {data ? (
          <div className="mt-6 grid gap-4 lg:grid-cols-2">
            <Card title="連線">
              <p className="text-sm text-admin-muted">
                資料庫：{String(data.config.database_host)}
              </p>
              <p className="text-sm text-admin-muted">
                Gateway：{String(data.config.public_gateway_port)}
              </p>
            </Card>

            <Card title="LLM Providers">
              <ul className="space-y-1 text-sm">
                {config
                  ? Object.entries(config)
                      .filter(([key]) => key.includes("api_key"))
                      .map(([key, value]) => (
                        <li key={key} className="flex justify-between gap-2">
                          <span className="text-admin-muted">{key}</span>
                          <span>{value}</span>
                        </li>
                      ))
                  : null}
              </ul>
            </Card>

            <Card title="LINE Bot">
              <p className="text-sm text-admin-muted">
                Channel：{data.line.line_channel_configured ? "已設定" : "未設定"}
              </p>
              <p className="text-sm text-admin-muted">
                {String(data.line.line_category_note)}
              </p>
              <p className="mt-2 break-all text-xs">
                {String(data.line.suggested_webhook_url)}
              </p>
              <Button variant="secondary" className="mt-3" onClick={() => void copyWebhook()}>
                {labels.actions.copy} Webhook 說明
              </Button>
            </Card>

            <Card title="ENTERTAINMENT 管線">
              <p className="text-sm">{String(data.ent.message)}</p>
              <div className="mt-2">
                <Badge tone={data.ent.dataset_ready ? "success" : "warning"}>
                  POI {String(data.ent.poi_count)}
                </Badge>
              </div>
            </Card>
          </div>
        ) : null}

        {providerResults ? (
          <Card title="LLM 測試結果" className="mt-6">
            <table className="w-full text-sm">
              <thead className="text-admin-muted">
                <tr>
                  <th className="py-2 text-left">Provider</th>
                  <th className="py-2 text-left">設定</th>
                  <th className="py-2 text-left">連線</th>
                </tr>
              </thead>
              <tbody>
                {providerResults.map((row) => (
                  <tr key={row.provider} className="border-t border-admin-border">
                    <td className="py-2">{row.provider}</td>
                    <td className="py-2">{row.configured ? "是" : "否"}</td>
                    <td className="py-2">
                      <Badge tone={row.ok ? "success" : "danger"}>
                        {row.ok ? "OK" : row.error ?? "失敗"}
                      </Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        ) : null}
      </AdminShell>
    </RequireAuth>
  );
}
