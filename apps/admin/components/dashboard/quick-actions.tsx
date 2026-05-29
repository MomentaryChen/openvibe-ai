import Link from "next/link";

import { Button } from "@/components/ui/button";
import { labels } from "@/lib/labels.zh";

type QuickActionsProps = {
  onRefresh: () => void;
  refreshing: boolean;
};

export function QuickActions({
  onRefresh,
  refreshing,
}: QuickActionsProps): JSX.Element {
  return (
    <div className="flex flex-wrap gap-2">
      <Button variant="secondary" loading={refreshing} onClick={onRefresh}>
        {labels.actions.refresh}
      </Button>
      <Link href="/import">
        <Button variant="secondary">{labels.actions.dryRun}</Button>
      </Link>
      <Link
        href="/tools/recommend?lat=25.033&lng=121.565&mood=雨天想吃熱湯"
      >
        <Button variant="secondary">{labels.nav.recommendDebug}</Button>
      </Link>
    </div>
  );
}
