"use client";

import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

export type TabItem = {
  id: string;
  label: string;
  content: ReactNode;
};

type TabsProps = {
  tabs: TabItem[];
  activeId: string;
  onChange: (id: string) => void;
};

export function Tabs({ tabs, activeId, onChange }: TabsProps): JSX.Element {
  const active: TabItem | undefined = tabs.find((tab) => tab.id === activeId);

  return (
    <div>
      <div className="flex flex-wrap gap-2 border-b border-admin-border pb-2">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => onChange(tab.id)}
            className={cn(
              "rounded-md px-3 py-1.5 text-sm",
              tab.id === activeId
                ? "bg-admin-accent/20 text-admin-accent"
                : "text-admin-muted hover:bg-white/5 hover:text-white",
            )}
          >
            {tab.label}
          </button>
        ))}
      </div>
      <div className="mt-4">{active?.content}</div>
    </div>
  );
}
