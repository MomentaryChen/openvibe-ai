import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

type CardProps = {
  title?: string;
  description?: string;
  children: ReactNode;
  className?: string;
};

export function Card({
  title,
  description,
  children,
  className,
}: CardProps): JSX.Element {
  return (
    <section
      className={cn(
        "rounded-lg border border-admin-border bg-admin-panel p-4",
        className,
      )}
    >
      {title ? <h3 className="font-medium text-white">{title}</h3> : null}
      {description ? (
        <p className="mt-1 text-sm text-admin-muted">{description}</p>
      ) : null}
      <div className={title || description ? "mt-3" : undefined}>{children}</div>
    </section>
  );
}
