/** Shared admin dashboard types. */

export type AlertItem = {
  level: string;
  message: string;
};

export type AdminStats = {
  poi_total: number;
  poi_by_type: Record<string, number>;
  semantic_cache: {
    entry_count: number;
    file_exists: boolean;
    file_size_bytes: number;
  };
  line_location_cache_valid: number;
  latest_import: Record<string, unknown> | null;
  days_since_last_successful_import: number | null;
  providers_configured: Record<string, boolean>;
  any_provider_configured: boolean;
  no_failover: boolean;
  import_job_running: boolean;
  alerts: AlertItem[];
  recommendation_ready?: boolean;
  overall_status?: "ok" | "degraded" | "down";
};

export type HealthCheck = {
  database_ok: boolean;
  database_error: string;
  line_bot_ok: boolean;
  line_bot_error: string;
};

export type ImportRun = {
  id: number;
  started_at: number;
  finished_at: number | null;
  status: string;
  rows_imported: number;
  error_message: string | null;
  triggered_by: string;
};

export type RecommendationLog = {
  id: number;
  created_at: number;
  source: string;
  status: string;
  category: string;
  mood_vibe: string;
  latitude: number;
  longitude: number;
  weather: string | null;
  provider_requested: string;
  provider_used: string | null;
  cached: boolean;
  execution_time_ms: number | null;
  item_count: number;
  error_message: string | null;
  recommendations_json?: string | null;
};
