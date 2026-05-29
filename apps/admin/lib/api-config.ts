/** Runtime API endpoints for admin clients (always via Next.js proxy). */

/** Must match `basePath` in apps/admin/next.config.mjs */
export const ADMIN_BASE_PATH: string = "/admin";

/**
 * Browser → Next `/admin/api/proxy/...` → ai-engine `/api/...`.
 * Do not use root `NEXT_PUBLIC_API_URL` (web/ngrok); admin is local-only.
 */
export const ADMIN_API_PREFIX: string = `${ADMIN_BASE_PATH}/api/proxy/v1/admin`;
