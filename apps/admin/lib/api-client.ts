/** Typed admin API client. */

import { ADMIN_API_PREFIX } from "@/lib/api-config";
import type { ImportRun } from "@/lib/types";

export type ImportRunRecord = ImportRun;
import { clearAdminApiKey, getAdminApiKey } from "@/lib/auth";

export class AdminApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function adminFetch<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const apiKey: string | null = getAdminApiKey();
  if (!apiKey) {
    throw new AdminApiError(401, "Not logged in");
  }

  const headers: HeadersInit = {
    "Content-Type": "application/json",
    "X-Admin-Key": apiKey,
    ...(options.headers ?? {}),
  };

  const response: Response = await fetch(`${ADMIN_API_PREFIX}${path}`, {
    ...options,
    headers,
  });

  if (response.status === 401) {
    clearAdminApiKey();
    if (typeof window !== "undefined") {
      window.location.href = "/admin/login";
    }
    throw new AdminApiError(401, "Unauthorized");
  }

  if (!response.ok) {
    const body: { detail?: string } = await response.json().catch(() => ({}));
    throw new AdminApiError(
      response.status,
      body.detail ?? `Request failed (${response.status})`,
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export const adminApi = {
  getStats: () => adminFetch<Record<string, unknown>>("/stats"),
  healthCheck: () => adminFetch<Record<string, unknown>>("/health-check"),
  listPois: (query: string) =>
    adminFetch<{ items: unknown[]; total: number }>(`/pois?${query}`),
  getPoi: (id: number) => adminFetch<Record<string, unknown>>(`/pois/${id}`),
  createPoi: (body: Record<string, unknown>) =>
    adminFetch<Record<string, unknown>>("/pois", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  updatePoi: (id: number, body: Record<string, unknown>) =>
    adminFetch<Record<string, unknown>>(`/pois/${id}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
  deletePoi: (id: number) =>
    adminFetch<Record<string, unknown>>(`/pois/${id}`, { method: "DELETE" }),
  listImportRuns: () =>
    adminFetch<{ items: unknown[] }>("/import-runs"),
  dryRunImport: () =>
    adminFetch<Record<string, unknown>>("/import-runs/dry-run", {
      method: "POST",
    }),
  triggerImport: () =>
    adminFetch<{ status: string; message: string; run_id: number | null }>(
      "/import-runs",
      { method: "POST" },
    ),
  getImportRun: (runId: number) =>
    adminFetch<ImportRunRecord>(`/import-runs/${runId}`),
  listSemanticCache: (limit = 100) =>
    adminFetch<{ stats: Record<string, unknown>; items: unknown[] }>(
      `/semantic-cache?limit=${limit}`,
    ),
  deleteSemanticCache: (body: Record<string, unknown>) =>
    adminFetch<{ removed: number }>("/semantic-cache", {
      method: "DELETE",
      body: JSON.stringify(body),
    }),
  listLineCache: (includeExpired = false) =>
    adminFetch<Record<string, unknown>>(
      `/line-location-cache?include_expired=${includeExpired}`,
    ),
  purgeLineCache: () =>
    adminFetch<{ removed: number }>(
      "/line-location-cache?purge_expired=true",
      { method: "DELETE" },
    ),
  deleteLineCacheUser: (userIdSuffix: string) =>
    adminFetch<{ removed: number }>("/line-location-cache", {
      method: "DELETE",
      body: JSON.stringify({ user_id_suffix: userIdSuffix }),
    }),
  listPrompts: () => adminFetch<{ items: string[]; active_prompt: string }>("/prompts"),
  getPrompt: (name: string) =>
    adminFetch<{ name: string; content: string }>(`/prompts/${encodeURIComponent(name)}`),
  debugRecommend: (body: Record<string, unknown>) =>
    adminFetch<Record<string, unknown>>("/debug/recommend", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  testProviders: () =>
    adminFetch<{ results: unknown[] }>("/providers/test", { method: "POST" }),
  lineBotInfo: () => adminFetch<Record<string, unknown>>("/line-bot/info"),
  entertainmentStatus: () =>
    adminFetch<Record<string, unknown>>("/entertainment/status"),
  getConfig: () => adminFetch<Record<string, unknown>>("/config"),
  getThirdPartyLimits: () => adminFetch<Record<string, unknown>>("/third-party-limits"),
  updateThirdPartyLimits: (body: Record<string, unknown>) =>
    adminFetch<Record<string, unknown>>("/third-party-limits", {
      method: "PUT",
      body: JSON.stringify(body),
    }),
  listRecommendationLogs: (query: string) =>
    adminFetch<{ items: unknown[]; total: number }>(`/recommendation-logs?${query}`),
  getRecommendationLog: (id: number) =>
    adminFetch<Record<string, unknown>>(`/recommendation-logs/${id}`),
};
