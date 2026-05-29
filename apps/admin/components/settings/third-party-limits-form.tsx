"use client";

import { FormEvent, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast-provider";
import { adminApi } from "@/lib/api-client";
import { labels } from "@/lib/labels.zh";

type LimitsSnapshot = {
  google_maps: {
    routing_enabled: boolean;
    daily_request_limit: number;
    daily_element_limit: number;
    monthly_element_limit: number;
    usage: {
      daily_requests: number;
      daily_elements: number;
      monthly_elements: number;
    };
  };
  llm: {
    gemini_daily_calls: number;
    openai_daily_calls: number;
    claude_daily_calls: number;
    usage: {
      daily_calls: Record<string, number>;
    };
  };
};

function UsageLine({
  label,
  used,
  limit,
}: {
  label: string;
  used: number;
  limit: number;
}): JSX.Element {
  const pct: number = limit > 0 ? Math.min(100, Math.round((used / limit) * 100)) : 0;
  return (
    <div className="text-sm">
      <div className="flex justify-between text-admin-muted">
        <span>{label}</span>
        <span>
          {used} / {limit}
        </span>
      </div>
      <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-admin-border">
        <div
          className={`h-full rounded-full ${pct >= 90 ? "bg-admin-danger" : "bg-admin-accent"}`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

export function ThirdPartyLimitsForm(): JSX.Element {
  const toast = useToast();
  const [snapshot, setSnapshot] = useState<LimitsSnapshot | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [gmEnabled, setGmEnabled] = useState(true);
  const [gmDailyRequests, setGmDailyRequests] = useState("80");
  const [gmDailyElements, setGmDailyElements] = useState("240");
  const [gmMonthlyElements, setGmMonthlyElements] = useState("4000");
  const [llmGemini, setLlmGemini] = useState("500");
  const [llmOpenai, setLlmOpenai] = useState("500");
  const [llmClaude, setLlmClaude] = useState("500");

  async function load(): Promise<void> {
    setLoading(true);
    try {
      const data = (await adminApi.getThirdPartyLimits()) as LimitsSnapshot;
      setSnapshot(data);
      setGmEnabled(data.google_maps.routing_enabled);
      setGmDailyRequests(String(data.google_maps.daily_request_limit));
      setGmDailyElements(String(data.google_maps.daily_element_limit));
      setGmMonthlyElements(String(data.google_maps.monthly_element_limit));
      setLlmGemini(String(data.llm.gemini_daily_calls));
      setLlmOpenai(String(data.llm.openai_daily_calls));
      setLlmClaude(String(data.llm.claude_daily_calls));
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "載入限制失敗");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    setSaving(true);
    try {
      const updated = (await adminApi.updateThirdPartyLimits({
        google_maps: {
          routing_enabled: gmEnabled,
          daily_request_limit: Number(gmDailyRequests),
          daily_element_limit: Number(gmDailyElements),
          monthly_element_limit: Number(gmMonthlyElements),
        },
        llm: {
          gemini_daily_calls: Number(llmGemini),
          openai_daily_calls: Number(llmOpenai),
          claude_daily_calls: Number(llmClaude),
        },
      })) as LimitsSnapshot;
      setSnapshot(updated);
      toast.success(labels.settings.limitsSaved);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "儲存失敗");
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return <p className="text-admin-muted">載入第三方限制…</p>;
  }

  const gmUsage = snapshot?.google_maps.usage;
  const llmUsage = snapshot?.llm.usage.daily_calls ?? {};

  return (
    <form onSubmit={(event) => void handleSubmit(event)} className="space-y-4">
      <Card title={labels.settings.thirdPartyLimits}>
        <p className="mb-4 text-sm text-admin-muted">{labels.settings.limitsHint}</p>

        <fieldset className="space-y-3">
          <legend className="text-sm font-medium text-white">Google Maps 路線</legend>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={gmEnabled}
              onChange={(event) => setGmEnabled(event.target.checked)}
            />
            啟用 Google Distance Matrix（關閉則僅用直線距離）
          </label>
          <div className="grid gap-3 sm:grid-cols-3">
            <Input
              label="每日請求上限"
              type="number"
              min={0}
              value={gmDailyRequests}
              onChange={(event) => setGmDailyRequests(event.target.value)}
            />
            <Input
              label="每日 elements 上限"
              type="number"
              min={0}
              value={gmDailyElements}
              onChange={(event) => setGmDailyElements(event.target.value)}
            />
            <Input
              label="每月 elements 上限"
              type="number"
              min={0}
              value={gmMonthlyElements}
              onChange={(event) => setGmMonthlyElements(event.target.value)}
            />
          </div>
          {gmUsage ? (
            <div className="mt-2 space-y-2">
              <UsageLine
                label="今日請求"
                used={gmUsage.daily_requests}
                limit={Number(gmDailyRequests)}
              />
              <UsageLine
                label="今日 elements"
                used={gmUsage.daily_elements}
                limit={Number(gmDailyElements)}
              />
              <UsageLine
                label="本月 elements"
                used={gmUsage.monthly_elements}
                limit={Number(gmMonthlyElements)}
              />
            </div>
          ) : null}
        </fieldset>

        <fieldset className="mt-6 space-y-3">
          <legend className="text-sm font-medium text-white">LLM 每日呼叫次數</legend>
          <p className="text-xs text-admin-muted">
            達上限後該 provider 會回 429，系統會嘗試 failover 至其他 provider（若已設定金鑰）。
          </p>
          <div className="grid gap-3 sm:grid-cols-3">
            <Input
              label="Gemini"
              type="number"
              min={0}
              value={llmGemini}
              onChange={(event) => setLlmGemini(event.target.value)}
            />
            <Input
              label="OpenAI"
              type="number"
              min={0}
              value={llmOpenai}
              onChange={(event) => setLlmOpenai(event.target.value)}
            />
            <Input
              label="Claude"
              type="number"
              min={0}
              value={llmClaude}
              onChange={(event) => setLlmClaude(event.target.value)}
            />
          </div>
          <div className="space-y-2">
            <UsageLine
              label="Gemini 今日"
              used={llmUsage.gemini ?? 0}
              limit={Number(llmGemini)}
            />
            <UsageLine
              label="OpenAI 今日"
              used={llmUsage.openai ?? 0}
              limit={Number(llmOpenai)}
            />
            <UsageLine
              label="Claude 今日"
              used={llmUsage.claude ?? 0}
              limit={Number(llmClaude)}
            />
          </div>
        </fieldset>

        <Button type="submit" variant="primary" className="mt-4" loading={saving}>
          {labels.actions.save}
        </Button>
      </Card>
    </form>
  );
}
