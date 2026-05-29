/** Runtime API endpoints for web clients. */

const DEFAULT_API_URL = "http://127.0.0.1:8000";

/**
 * Resolve public base URL.
 * Empty string means same-origin paths (nginx gateway in Docker / single ngrok URL).
 */
function resolvePublicBaseUrl(
  explicit: string | undefined,
  localDevFallback: string,
): string {
  if (explicit === "") {
    return "";
  }
  if (explicit) {
    return explicit.replace(/\/$/, "");
  }
  return localDevFallback;
}

export const API_BASE_URL: string = resolvePublicBaseUrl(
  process.env.NEXT_PUBLIC_API_URL,
  DEFAULT_API_URL,
);

export const RECOMMEND_API_URL: string = API_BASE_URL
  ? `${API_BASE_URL}/api/v1/recommend`
  : "/api/v1/recommend";
