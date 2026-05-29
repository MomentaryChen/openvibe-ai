"use client";

import { useState } from "react";

type JsonPanelProps = {
  title?: string;
  data: unknown;
};

export function JsonPanel({
  title = "工程師檢視（JSON）",
  data,
}: JsonPanelProps): JSX.Element {
  const [open, setOpen] = useState(false);

  return (
    <div className="rounded-lg border border-admin-border bg-admin-bg">
      <button
        type="button"
        className="flex w-full items-center justify-between px-4 py-2 text-left text-sm text-admin-muted hover:text-white"
        onClick={() => setOpen((value) => !value)}
      >
        <span>{title}</span>
        <span>{open ? "收起" : "展開"}</span>
      </button>
      {open ? (
        <pre className="max-h-96 overflow-auto border-t border-admin-border p-4 text-xs text-slate-300">
          {JSON.stringify(data, null, 2)}
        </pre>
      ) : null}
    </div>
  );
}
