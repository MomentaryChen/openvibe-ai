"use client";

import { useEffect, useState } from "react";

import { AdminShell } from "@/components/layout/admin-shell";
import { PageHeader } from "@/components/layout/page-header";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { RequireAuth } from "@/components/require-auth";
import { adminApi } from "@/lib/api-client";
import { labels } from "@/lib/labels.zh";

export default function PromptsPage(): JSX.Element {
  const [files, setFiles] = useState<string[]>([]);
  const [active, setActive] = useState("");
  const [selected, setSelected] = useState("");
  const [content, setContent] = useState("");

  useEffect(() => {
    void adminApi.listPrompts().then((data) => {
      setFiles(data.items);
      setActive(data.active_prompt);
      const initial: string = data.active_prompt || data.items[0] || "";
      setSelected(initial);
    });
  }, []);

  useEffect(() => {
    if (!selected) {
      return;
    }
    void adminApi.getPrompt(selected).then((data) => setContent(data.content));
  }, [selected]);

  return (
    <RequireAuth>
      <AdminShell pageTitle={labels.nav.prompts}>
        <PageHeader
          title={labels.nav.prompts}
          description="唯讀檢視 ai-engine 使用的 Prompt 檔案。修改請透過 Git 部署。"
        />
        <Alert level="info">請勿在此直接編輯；變更應提交至 packages/ai-engine/prompts/。</Alert>

        <div className="mt-6 flex flex-col gap-4 lg:flex-row">
          <ul className="w-full shrink-0 space-y-1 lg:w-48">
            {files.map((file) => (
              <li key={file}>
                <button
                  type="button"
                  onClick={() => setSelected(file)}
                  className={`flex w-full items-center justify-between rounded-md px-3 py-2 text-left text-sm ${
                    selected === file
                      ? "bg-admin-accent/20 text-admin-accent"
                      : "text-admin-muted hover:bg-white/5"
                  }`}
                >
                  <span>{file}</span>
                  {file === active ? <Badge tone="success">使用中</Badge> : null}
                </button>
              </li>
            ))}
          </ul>
          <pre className="min-h-[320px] flex-1 overflow-auto rounded-lg border border-admin-border bg-admin-bg p-4 text-xs leading-relaxed text-slate-300">
            {content || "請選擇檔案"}
          </pre>
        </div>
      </AdminShell>
    </RequireAuth>
  );
}
