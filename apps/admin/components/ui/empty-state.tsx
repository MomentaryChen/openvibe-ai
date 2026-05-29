import type { ReactNode } from "react";

type EmptyStateProps = {
  title: string;
  description?: string;
  action?: ReactNode;
};

export function EmptyState({
  title,
  description,
  action,
}: EmptyStateProps): JSX.Element {
  return (
    <div className="rounded-lg border border-dashed border-admin-border bg-admin-panel/50 px-6 py-12 text-center">
      <p className="text-lg font-medium text-white">{title}</p>
      {description ? (
        <p className="mt-2 text-sm text-admin-muted">{description}</p>
      ) : null}
      {action ? <div className="mt-4 flex justify-center">{action}</div> : null}
    </div>
  );
}
