"use client";

import { useSearchParams } from "next/navigation";
import { FormEvent, useState } from "react";

import { AdminShell } from "@/components/layout/admin-shell";
import { PageHeader } from "@/components/layout/page-header";
import { RecommendResult } from "@/components/tools/recommend-result";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Alert } from "@/components/ui/alert";
import { PageSuspense } from "@/components/ui/page-suspense";
import { RequireAuth } from "@/components/require-auth";
import { adminApi } from "@/lib/api-client";
import { labels } from "@/lib/labels.zh";

function RecommendDebugPageContent(): JSX.Element {
  const searchParams = useSearchParams();
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    setLoading(true);
    setError("");
    const form = new FormData(event.currentTarget);
    try {
      const data = await adminApi.debugRecommend({
        latitude: Number(form.get("latitude")),
        longitude: Number(form.get("longitude")),
        mood_vibe: String(form.get("mood_vibe")),
        weather: String(form.get("weather")),
        category: String(form.get("category")),
        provider: String(form.get("provider")),
        skip_cache: form.get("skip_cache") === "on",
      });
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "請求失敗");
    } finally {
      setLoading(false);
    }
  }

  return (
    <RequireAuth>
      <AdminShell pageTitle={labels.nav.recommendDebug}>
        <PageHeader
          title={labels.nav.recommendDebug}
          description="模擬一次 /api/v1/recommend，用於排查 503、快取命中或 LLM 失敗。LINE Bot 目前固定 category=EATS。"
        />

        <form onSubmit={handleSubmit} className="grid max-w-2xl gap-6">
          <fieldset className="space-y-3 rounded-lg border border-admin-border p-4">
            <legend className="px-1 text-sm font-medium text-white">情境</legend>
            <Input
              name="mood_vibe"
              label="Mood vibe"
              defaultValue={searchParams.get("mood") ?? "雨天想吃熱湯"}
              required
            />
            <Input name="weather" label="天氣" defaultValue="unknown" />
            <label className="block text-sm text-admin-muted">
              類別
              <select
                name="category"
                defaultValue="EATS"
                className="mt-1 w-full rounded-md border border-admin-border bg-admin-bg px-3 py-2"
              >
                <option value="EATS">EATS</option>
                <option value="ENTERTAINMENT">ENTERTAINMENT</option>
              </select>
            </label>
          </fieldset>

          <fieldset className="space-y-3 rounded-lg border border-admin-border p-4">
            <legend className="px-1 text-sm font-medium text-white">位置</legend>
            <Input
              name="latitude"
              label="緯度"
              type="number"
              step="any"
              defaultValue={searchParams.get("lat") ?? "25.033"}
              required
            />
            <Input
              name="longitude"
              label="經度"
              type="number"
              step="any"
              defaultValue={searchParams.get("lng") ?? "121.565"}
              required
            />
          </fieldset>

          <fieldset className="space-y-3 rounded-lg border border-admin-border p-4">
            <legend className="px-1 text-sm font-medium text-white">進階</legend>
            <label className="block text-sm text-admin-muted">
              Provider
              <select
                name="provider"
                defaultValue="gmini"
                className="mt-1 w-full rounded-md border border-admin-border bg-admin-bg px-3 py-2"
              >
                <option value="gmini">Gemini (gmini)</option>
                <option value="openai">OpenAI</option>
                <option value="claude">Claude</option>
              </select>
            </label>
            <label className="flex items-center gap-2 text-sm text-admin-muted">
              <input name="skip_cache" type="checkbox" defaultChecked />
              跳過語意快取
            </label>
          </fieldset>

          <Button type="submit" variant="primary" loading={loading}>
            {labels.actions.runRecommend}
          </Button>
        </form>

        {error ? <Alert level="error">{error}</Alert> : null}
        {result ? <RecommendResult result={result} /> : null}
      </AdminShell>
    </RequireAuth>
  );
}

export default function RecommendDebugPage(): JSX.Element {
  return (
    <PageSuspense>
      <RecommendDebugPageContent />
    </PageSuspense>
  );
}
