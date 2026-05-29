import Link from "next/link";
import type { ReactNode } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { formatAlertLevel } from "@/lib/format";
import type { AlertItem } from "@/lib/types";

type AlertListProps = {
  alerts: AlertItem[];
};

function alertAction(alert: AlertItem): ReactNode {
  if (alert.message.includes("ENTERTAINMENT")) {
    return (
      <Link href="/settings">
        <Button variant="secondary">查看娛樂管線</Button>
      </Link>
    );
  }
  if (alert.message.includes("import")) {
    return (
      <Link href="/import">
        <Button variant="secondary">前往同步</Button>
      </Link>
    );
  }
  if (alert.message.includes("provider") || alert.message.includes("LLM")) {
    return (
      <Link href="/settings">
        <Button variant="secondary">系統設定</Button>
      </Link>
    );
  }
  return null;
}

export function AlertList({ alerts }: AlertListProps): JSX.Element | null {
  if (alerts.length === 0) {
    return (
      <Alert level="info" title="一切正常">
        目前沒有待處理警示。
      </Alert>
    );
  }

  return (
    <div className="space-y-3">
      {alerts.map((alert) => (
        <Alert
          key={alert.message}
          level={formatAlertLevel(alert.level)}
          action={alertAction(alert)}
        >
          {alert.message}
        </Alert>
      ))}
    </div>
  );
}
