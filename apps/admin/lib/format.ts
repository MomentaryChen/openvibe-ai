/** Formatting helpers for admin UI. */

export function formatUnixTime(timestamp: number | null | undefined): string {
  if (timestamp == null) {
    return "—";
  }
  return new Date(timestamp * 1000).toLocaleString("zh-TW");
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) {
    return `${bytes} B`;
  }
  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export type AlertLevel = "error" | "warning" | "info";

export function formatAlertLevel(level: string): AlertLevel {
  if (level === "error") {
    return "error";
  }
  if (level === "warning") {
    return "warning";
  }
  return "info";
}

export function truncateText(text: string, maxLength: number): string {
  if (text.length <= maxLength) {
    return text;
  }
  return `${text.slice(0, maxLength)}…`;
}
