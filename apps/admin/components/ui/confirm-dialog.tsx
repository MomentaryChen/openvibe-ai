"use client";

import { useState, type ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Modal } from "@/components/ui/modal";
import { labels } from "@/lib/labels.zh";

type ConfirmDialogProps = {
  open: boolean;
  onClose: () => void;
  onConfirm: () => void | Promise<void>;
  title: string;
  description: ReactNode;
  confirmLabel?: string;
  confirmWord?: string;
  loading?: boolean;
  danger?: boolean;
};

export function ConfirmDialog({
  open,
  onClose,
  onConfirm,
  title,
  description,
  confirmLabel = labels.actions.confirm,
  confirmWord,
  loading = false,
  danger = false,
}: ConfirmDialogProps): JSX.Element {
  const [typed, setTyped] = useState("");

  const wordMatch: boolean = !confirmWord || typed === confirmWord;

  function handleClose(): void {
    setTyped("");
    onClose();
  }

  return (
    <Modal open={open} onClose={handleClose} title={title}>
      <div className="space-y-4 text-sm text-admin-muted">{description}</div>
      {confirmWord ? (
        <div className="mt-4">
          <Input
            label={`請輸入 ${confirmWord} 以確認`}
            value={typed}
            onChange={(event) => setTyped(event.target.value)}
            autoComplete="off"
          />
        </div>
      ) : null}
      <div className="mt-6 flex justify-end gap-2">
        <Button variant="ghost" onClick={handleClose}>
          {labels.actions.cancel}
        </Button>
        <Button
          variant={danger ? "danger" : "primary"}
          loading={loading}
          disabled={!wordMatch}
          onClick={() => void onConfirm()}
        >
          {confirmLabel}
        </Button>
      </div>
    </Modal>
  );
}
