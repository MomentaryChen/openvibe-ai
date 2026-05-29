/** Resolve ai-engine base URL for server-side admin proxy. */

export function getAdminBackendUrl(): string {
  const explicit: string | undefined = process.env.ADMIN_BACKEND_URL?.trim();
  if (explicit) {
    return explicit.replace(/\/$/, "");
  }
  const gatewayPort: string = process.env.PUBLIC_GATEWAY_PORT?.trim() || "8088";
  return `http://127.0.0.1:${gatewayPort}`;
}
