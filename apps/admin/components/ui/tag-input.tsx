"use client";

import { useState, type KeyboardEvent } from "react";

import { cn } from "@/lib/cn";

type TagInputProps = {
  value: string[];
  onChange: (tags: string[]) => void;
  placeholder?: string;
};

export function TagInput({
  value,
  onChange,
  placeholder = "輸入後按 Enter",
}: TagInputProps): JSX.Element {
  const [draft, setDraft] = useState("");

  function addTag(raw: string): void {
    const tag: string = raw.trim();
    if (!tag || value.includes(tag)) {
      return;
    }
    onChange([...value, tag]);
    setDraft("");
  }

  function onKeyDown(event: KeyboardEvent<HTMLInputElement>): void {
    if (event.key === "Enter") {
      event.preventDefault();
      addTag(draft);
    }
  }

  return (
    <div className="rounded-md border border-admin-border bg-admin-bg p-2">
      <div className="flex flex-wrap gap-2">
        {value.map((tag) => (
          <span
            key={tag}
            className="inline-flex items-center gap-1 rounded-full bg-admin-accent/15 px-2 py-1 text-xs text-admin-accent"
          >
            {tag}
            <button
              type="button"
              className="text-admin-muted hover:text-white"
              onClick={() => onChange(value.filter((item) => item !== tag))}
              aria-label={`移除 ${tag}`}
            >
              ×
            </button>
          </span>
        ))}
        <input
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={onKeyDown}
          placeholder={placeholder}
          className={cn(
            "min-w-[120px] flex-1 bg-transparent px-1 py-1 text-sm text-white outline-none",
          )}
        />
      </div>
    </div>
  );
}
