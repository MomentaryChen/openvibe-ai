import type { InputHTMLAttributes } from "react";

import { cn } from "@/lib/cn";

type InputProps = InputHTMLAttributes<HTMLInputElement> & {
  label?: string;
};

export function Input({ label, className, id, ...props }: InputProps): JSX.Element {
  const inputId: string | undefined = id ?? (label ? `field-${label}` : undefined);
  return (
    <label className="block text-sm">
      {label ? <span className="text-admin-muted">{label}</span> : null}
      <input
        id={inputId}
        className={cn(
          "mt-1 w-full rounded-md border border-admin-border bg-admin-bg px-3 py-2 text-white placeholder:text-admin-muted/60",
          className,
        )}
        {...props}
      />
    </label>
  );
}
