import { useState } from "react";

import { useToast } from "@/app/toast";
import { ConfirmDialog } from "@/components/Dialog";
import { Button } from "@/components/ui";
import { api } from "@/lib/api";
import { conflictMessage } from "@/lib/mutations";
import { TRANSITION_LABELS, label } from "@/lib/labels";
import { useQueryClient } from "@tanstack/react-query";

export type TransitionSpec = {
  /** Requires a typed reason in a dialog. */
  reason?: { label: string; min?: number; required?: boolean };
  confirm?: string;
  tone?: "primary" | "secondary" | "danger" | "dark";
  success?: string;
};

/**
 * Renders the workflow actions the server says are allowed for this user and record.
 * Business gates are enforced server-side; failures come back as readable messages.
 */
export function TransitionBar({
  path,
  version,
  allowed,
  specs,
  hidden = [],
  primary,
}: {
  path: string;
  version: number;
  allowed: string[];
  specs: Record<string, TransitionSpec>;
  hidden?: string[];
  primary?: string[];
}) {
  const qc = useQueryClient();
  const toast = useToast();
  const [pending, setPending] = useState<string | null>(null);
  const [dialog, setDialog] = useState<string | null>(null);

  async function run(action: string, reason = "") {
    setPending(action);
    try {
      await api(path, { method: "POST", body: { action, expected_version: version, reason } });
      await qc.invalidateQueries();
      toast.success(specs[action]?.success ?? `${label(TRANSITION_LABELS, action)}: done`);
    } catch (err) {
      await qc.invalidateQueries();
      throw err;
    } finally {
      setPending(null);
    }
  }

  const visible = allowed.filter((a) => !hidden.includes(a));
  if (visible.length === 0) return null;
  const current = dialog ? specs[dialog] : undefined;

  return (
    <div className="flex flex-wrap gap-2" data-testid="transitions">
      {visible.map((action) => {
        const spec = specs[action] ?? {};
        const isPrimary = primary?.includes(action);
        return (
          <Button
            key={action}
            variant={spec.tone ?? (isPrimary ? "primary" : "secondary")}
            loading={pending === action}
            disabled={pending !== null && pending !== action}
            onClick={() => {
              if (spec.reason || spec.confirm) setDialog(action);
              else
                run(action).catch((err) => {
                  toast.error(conflictMessage(err));
                });
            }}
          >
            {label(TRANSITION_LABELS, action)}
          </Button>
        );
      })}
      {dialog ? (
        <ConfirmDialog
          open
          onOpenChange={(o) => !o && setDialog(null)}
          title={`${label(TRANSITION_LABELS, dialog)}?`}
          description={current?.confirm}
          confirmLabel={label(TRANSITION_LABELS, dialog)}
          reasonLabel={current?.reason?.label}
          reasonRequired={current?.reason?.required ?? Boolean(current?.reason)}
          minLength={current?.reason?.min ?? 10}
          tone={current?.tone === "danger" ? "danger" : "dark"}
          onConfirm={(reason) => run(dialog, reason).catch((err) => Promise.reject(new Error(conflictMessage(err), { cause: err })))}
        />
      ) : null}
    </div>
  );
}
