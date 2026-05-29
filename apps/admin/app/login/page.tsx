"use client";

import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast-provider";
import { ADMIN_API_PREFIX } from "@/lib/api-config";
import { PROXY_HINT, LOCAL_BACKEND_HINT } from "@/lib/connection-status";
import { setAdminApiKey } from "@/lib/auth";
import { labels } from "@/lib/labels.zh";

export default function LoginPage(): JSX.Element {
  const router = useRouter();
  const toast = useToast();
  const [apiKey, setApiKey] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    setLoading(true);
    setError("");

    try {
      const response: Response = await fetch(`${ADMIN_API_PREFIX}/stats`, {
        headers: { "X-Admin-Key": apiKey },
      });
      if (!response.ok) {
        const body: { detail?: string } = await response.json().catch(() => ({}));
        const detail: string = body.detail ?? `HTTP ${response.status}`;
        if (response.status === 503 && detail.includes("ADMIN_API_KEY")) {
          setError(
            "後端未設定 ADMIN_API_KEY。請在 repo 根目錄 .env 設定後重啟 ai-engine。",
          );
          return;
        }
        if (response.status === 401) {
          setError("API Key 錯誤，請與 .env 的 ADMIN_API_KEY 保持一致。");
          return;
        }
        setError(detail);
        return;
      }
      setAdminApiKey(apiKey);
      toast.success("登入成功");
      router.push("/");
    } catch {
      setError(
        "無法連線至後端。請確認 Docker gateway（8088）或本機 uvicorn（8000）已啟動，並檢查 apps/admin/.env.local。",
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center p-6">
      <form
        onSubmit={handleSubmit}
        className="w-full max-w-md rounded-xl border border-admin-border bg-admin-panel p-8"
      >
        <h1 className="text-xl font-semibold text-white">{labels.login.title}</h1>
        <p className="mt-2 text-sm text-admin-muted">{labels.login.hint}</p>
        <p className="mt-2 text-xs text-admin-muted">{PROXY_HINT}</p>
        <p className="mt-1 text-xs text-admin-muted">{LOCAL_BACKEND_HINT}</p>

        <div className="mt-6">
          <Input
            label={labels.login.apiKeyLabel}
            id="apiKey"
            type="password"
            value={apiKey}
            onChange={(event) => setApiKey(event.target.value)}
            required
          />
        </div>

        {error ? (
          <div className="mt-4">
            <Alert level="error">{error}</Alert>
          </div>
        ) : null}

        <Button type="submit" className="mt-6 w-full" loading={loading}>
          {labels.login.submit}
        </Button>
      </form>
    </div>
  );
}
