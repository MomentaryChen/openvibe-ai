"use client";

import { useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { DryRunSummary } from "@/components/import/dry-run-summary";
import { AdminShell } from "@/components/layout/admin-shell";
import { PageHeader } from "@/components/layout/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { Alert } from "@/components/ui/alert";
import { useToast } from "@/components/ui/toast-provider";
import { PageSuspense } from "@/components/ui/page-suspense";
import { RequireAuth } from "@/components/require-auth";
import { adminApi } from "@/lib/api-client";
import { formatUnixTime } from "@/lib/format";
import { labels } from "@/lib/labels.zh";
import type { ImportRun } from "@/lib/types";

function statusTone(status: string): "success" | "warning" | "danger" | "neutral" {
  if (status === "success") {
    return "success";
  }
  if (status === "failed") {
    return "danger";
  }
  if (status === "running") {
    return "warning";
  }
  return "neutral";
}

function ImportPageContent(): JSX.Element {
  const searchParams = useSearchParams();
  const toast = useToast();
  const [runs, setRuns] = useState<ImportRun[]>([]);
  const [dryRun, setDryRun] = useState<Record<string, unknown> | null>(null);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [importing, setImporting] = useState(false);
  const [pollingRunId, setPollingRunId] = useState<number | null>(null);
  const [error, setError] = useState("");

  const loadRuns = useCallback(async (): Promise<void> => {
    const data = await adminApi.listImportRuns();
    setRuns(data.items as ImportRun[]);
  }, []);

  useEffect(() => {
    void loadRuns().catch((err) =>
      setError(err instanceof Error ? err.message : "載入失敗"),
    );
  }, [loadRuns]);

  useEffect(() => {
    if (searchParams.get("dry") === "1") {
      void handleDryRun();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchParams]);

  useEffect(() => {
    if (pollingRunId === null) {
      return;
    }
    const timer: number = window.setInterval(async () => {
      try {
        const run: ImportRun = await adminApi.getImportRun(pollingRunId);
        if (run.status !== "running") {
          window.clearInterval(timer);
          setPollingRunId(null);
          setImporting(false);
          await loadRuns();
          if (run.status === "success") {
            toast.success(`同步完成，寫入 ${run.rows_imported} 筆`);
          } else {
            toast.error(run.error_message ?? "同步失敗");
          }
        }
      } catch {
        window.clearInterval(timer);
        setPollingRunId(null);
        setImporting(false);
      }
    }, 2000);
    return () => window.clearInterval(timer);
  }, [pollingRunId, loadRuns, toast]);

  async function handleDryRun(): Promise<void> {
    setError("");
    try {
      const result = await adminApi.dryRunImport();
      setDryRun(result);
      toast.info("Dry-run 完成");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Dry-run 失敗");
    }
  }

  async function handleTrigger(): Promise<void> {
    setConfirmOpen(false);
    setImporting(true);
    try {
      const result = await adminApi.triggerImport();
      if (result.run_id) {
        setPollingRunId(result.run_id);
      }
      toast.info(labels.import.running);
      await loadRuns();
    } catch (err) {
      setImporting(false);
      toast.error(err instanceof Error ? err.message : "觸發失敗");
    }
  }

  return (
    <RequireAuth>
      <AdminShell pageTitle={labels.nav.import}>
        <PageHeader
          title={labels.nav.import}
          description="從台灣開放資料全量同步 POI。執行前請先 Dry-run，正式同步會覆寫整張 pois 表。"
          actions={
            <>
              <Button variant="secondary" onClick={() => void handleDryRun()}>
                {labels.actions.dryRun}
              </Button>
              <Button
                variant="danger"
                disabled={!dryRun || importing}
                onClick={() => setConfirmOpen(true)}
              >
                {labels.actions.triggerImport}
              </Button>
            </>
          }
        />

        {importing ? (
          <Alert level="warning" title={labels.import.running}>
            請稍候，完成後會自動更新狀態。
          </Alert>
        ) : null}

        {error ? <Alert level="error">{error}</Alert> : null}
        {dryRun ? <DryRunSummary data={dryRun} /> : null}

        <Card title="同步紀錄" className="mt-6">
          <div className="overflow-x-auto">
            <table className="min-w-full text-left text-sm">
              <thead className="text-admin-muted">
                <tr>
                  <th className="px-3 py-2">ID</th>
                  <th className="px-3 py-2">狀態</th>
                  <th className="px-3 py-2">筆數</th>
                  <th className="px-3 py-2">開始</th>
                  <th className="px-3 py-2">觸發</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((run) => (
                  <tr key={run.id} className="border-t border-admin-border">
                    <td className="px-3 py-2">{run.id}</td>
                    <td className="px-3 py-2">
                      <Badge tone={statusTone(run.status)}>{run.status}</Badge>
                    </td>
                    <td className="px-3 py-2">{run.rows_imported}</td>
                    <td className="px-3 py-2 text-admin-muted">
                      {formatUnixTime(run.started_at)}
                    </td>
                    <td className="px-3 py-2 text-admin-muted">
                      {run.triggered_by}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <ConfirmDialog
          open={confirmOpen}
          onClose={() => setConfirmOpen(false)}
          onConfirm={handleTrigger}
          title={labels.import.confirmTitle}
          description={labels.import.confirmDesc}
          confirmWord={labels.import.confirmWord}
          confirmLabel={labels.actions.triggerImport}
          danger
          loading={importing}
        />
      </AdminShell>
    </RequireAuth>
  );
}

export default function ImportPage(): JSX.Element {
  return (
    <PageSuspense>
      <ImportPageContent />
    </PageSuspense>
  );
}
