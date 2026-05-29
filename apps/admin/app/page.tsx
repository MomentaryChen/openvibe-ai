"use client";

import { useCallback, useMemo } from "react";

import { AlertList } from "@/components/dashboard/alert-list";
import { HealthSummary } from "@/components/dashboard/health-summary";
import { MetricCard } from "@/components/dashboard/metric-card";
import { QuickActions } from "@/components/dashboard/quick-actions";
import { StatusHero } from "@/components/dashboard/status-hero";
import { AdminShell } from "@/components/layout/admin-shell";
import { PageHeader } from "@/components/layout/page-header";
import { Alert } from "@/components/ui/alert";
import { Skeleton } from "@/components/ui/skeleton";
import { RequireAuth } from "@/components/require-auth";
import { adminApi } from "@/lib/api-client";
import { useAdminQuery } from "@/lib/hooks/use-admin-query";
import { labels } from "@/lib/labels.zh";
import type { AdminStats, HealthCheck } from "@/lib/types";

export default function DashboardPage(): JSX.Element {
  const loadDashboard = useCallback(async () => {
    const [stats, health] = await Promise.all([
      adminApi.getStats(),
      adminApi.healthCheck(),
    ]);
    return {
      stats: stats as AdminStats,
      health: health as HealthCheck,
    };
  }, []);

  const { data, loading, error, refetch } = useAdminQuery(loadDashboard, []);

  const refreshing: boolean = loading && data !== null;

  const stats: AdminStats | undefined = data?.stats;
  const health: HealthCheck | undefined = data?.health;

  const poiByType = useMemo(
    () => stats?.poi_by_type ?? {},
    [stats?.poi_by_type],
  );

  return (
    <RequireAuth>
      <AdminShell
        pageTitle={labels.nav.overview}
        onRefresh={() => void refetch()}
        refreshing={refreshing}
      >
        <PageHeader
          title={labels.nav.overview}
          description="一屏掌握推薦服務是否可正常運作，並快速處理警示。"
          actions={
            stats ? (
              <QuickActions
                onRefresh={() => void refetch()}
                refreshing={refreshing}
              />
            ) : undefined
          }
        />

        {error ? <Alert level="error">{error}</Alert> : null}

        {loading && !data ? (
          <div className="space-y-4">
            <Skeleton className="h-32 w-full" />
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <Skeleton className="h-24" />
              <Skeleton className="h-24" />
              <Skeleton className="h-24" />
              <Skeleton className="h-24" />
            </div>
          </div>
        ) : null}

        {stats && health ? (
          <div className="space-y-8">
            <StatusHero stats={stats} />

            <section>
              <h3 className="mb-3 text-sm font-medium uppercase tracking-wide text-admin-muted">
                關鍵指標
              </h3>
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <MetricCard
                  label="POI 總數"
                  value={stats.poi_total}
                  href="/pois"
                />
                <MetricCard
                  label="EATS"
                  value={poiByType.EATS ?? 0}
                  href="/pois?type=EATS"
                />
                <MetricCard
                  label="ENTERTAINMENT"
                  value={poiByType.ENTERTAINMENT ?? 0}
                  href="/pois?type=ENTERTAINMENT"
                />
                <MetricCard
                  label="語意快取"
                  value={stats.semantic_cache.entry_count}
                  href="/cache?tab=semantic"
                />
                <MetricCard
                  label="LINE 有效位置"
                  value={stats.line_location_cache_valid}
                  href="/cache?tab=line"
                />
              </div>
            </section>

            <section>
              <h3 className="mb-3 text-sm font-medium uppercase tracking-wide text-admin-muted">
                待處理警示
              </h3>
              <AlertList alerts={stats.alerts} />
            </section>

            <HealthSummary health={health} />
          </div>
        ) : null}
      </AdminShell>
    </RequireAuth>
  );
}
