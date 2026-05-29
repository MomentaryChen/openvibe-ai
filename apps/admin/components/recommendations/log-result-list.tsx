import { Card } from "@/components/ui/card";

type LogRecommendation = {
  name: string;
  type: string;
  confidence_score: number;
  reason?: string;
};

type LogResultListProps = {
  items: LogRecommendation[];
};

export function LogResultList({ items }: LogResultListProps): JSX.Element {
  if (items.length === 0) {
    return <p className="text-sm text-admin-muted">無推薦結果</p>;
  }

  return (
    <div className="space-y-3">
      {items.map((item) => (
        <Card key={item.name} title={item.name}>
          <div className="flex flex-wrap items-center gap-2 text-xs text-admin-muted">
            <span>{item.type}</span>
            <span>信心 {Math.round(item.confidence_score * 100)}%</span>
          </div>
          {item.reason ? (
            <p className="mt-2 text-sm text-admin-muted">{item.reason}</p>
          ) : null}
        </Card>
      ))}
    </div>
  );
}
