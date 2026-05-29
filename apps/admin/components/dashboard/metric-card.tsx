import Link from "next/link";

type MetricCardProps = {
  label: string;
  value: string | number;
  hint?: string;
  href?: string;
};

export function MetricCard({
  label,
  value,
  hint,
  href,
}: MetricCardProps): JSX.Element {
  const body = (
    <div className="rounded-lg border border-admin-border bg-admin-panel p-4 transition hover:border-admin-accent/40">
      <p className="text-xs uppercase tracking-wide text-admin-muted">{label}</p>
      <p className="mt-2 text-2xl font-semibold text-white">{value}</p>
      {hint ? <p className="mt-1 text-xs text-admin-muted">{hint}</p> : null}
    </div>
  );

  if (href) {
    return <Link href={href}>{body}</Link>;
  }
  return body;
}
