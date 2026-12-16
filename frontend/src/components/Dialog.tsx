import * as RDialog from "@radix-ui/react-dialog";
import clsx from "clsx";
import { X } from "lucide-react";
import { useState, type ReactNode } from "react";

import { Button, Field, InlineError, Textarea } from "@/components/ui";

export function Modal({
  open,
  onOpenChange,
  title,
  description,
  children,
  footer,
  wide,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description?: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
  wide?: boolean;
}) {
  return (
    <RDialog.Root open={open} onOpenChange={onOpenChange}>
      <RDialog.Portal>
        <RDialog.Overlay className="fixed inset-0 z-40 bg-navy-950/50" />
        <RDialog.Content
          className={clsx(
            "fixed z-50 flex max-h-[92dvh] w-full flex-col bg-surface shadow-pop focus:outline-none",
            "bottom-0 left-0 rounded-t-xl sm:bottom-auto sm:left-1/2 sm:top-[8vh] sm:-translate-x-1/2 sm:rounded-lg",
            wide ? "sm:max-w-2xl" : "sm:max-w-lg",
          )}
        >
          <div className="flex items-start justify-between gap-4 border-b border-line px-5 py-4">
            <div>
              <RDialog.Title className="text-base font-semibold text-ink">{title}</RDialog.Title>
              {description ? <RDialog.Description className="mt-1 text-[13px] text-muted">{description}</RDialog.Description> : <RDialog.Description className="sr-only">{title}</RDialog.Description>}
            </div>
            <RDialog.Close asChild>
              <button type="button" className="-m-1 rounded p-1 text-muted hover:bg-hover hover:text-ink" aria-label="Close">
                <X className="size-4" aria-hidden />
              </button>
            </RDialog.Close>
          </div>
          <div className="overflow-y-auto px-5 py-4">{children}</div>
          {footer ? <div className="flex flex-col-reverse gap-2 border-t border-line px-5 py-3 sm:flex-row sm:justify-end">{footer}</div> : null}
        </RDialog.Content>
      </RDialog.Portal>
    </RDialog.Root>
  );
}

/** Confirmation with an optional or required reason. Resolves only after the server confirms. */
export function ConfirmDialog({
  open,
  onOpenChange,
  title,
  description,
  confirmLabel,
  reasonLabel,
  reasonRequired,
  minLength = 10,
  tone = "primary",
  onConfirm,
  extra,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description?: ReactNode;
  confirmLabel: string;
  reasonLabel?: string;
  reasonRequired?: boolean;
  minLength?: number;
  tone?: "primary" | "danger" | "dark";
  onConfirm: (reason: string) => Promise<unknown>;
  extra?: ReactNode;
}) {
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [fieldError, setFieldError] = useState<string | undefined>();
  const [busy, setBusy] = useState(false);
  const tooShort = reasonRequired && reason.trim().length < minLength;

  async function submit() {
    if (tooShort) {
      setFieldError(`Enter at least ${minLength} characters.`);
      return;
    }
    setBusy(true);
    setError(null);
    setFieldError(undefined);
    try {
      await onConfirm(reason.trim());
      setReason("");
      onOpenChange(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "That didn't work.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal
      open={open}
      onOpenChange={(o) => {
        if (!o) {
          setError(null);
          setFieldError(undefined);
        }
        onOpenChange(o);
      }}
      title={title}
      description={description}
      footer={
        <>
          <Button onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button variant={tone === "danger" ? "danger" : tone} loading={busy} onClick={submit}>
            {confirmLabel}
          </Button>
        </>
      }
    >
      <div className="space-y-3">
        {extra}
        {reasonLabel ? (
          <Field id="confirm-reason" label={reasonLabel} required={reasonRequired} hint={reasonRequired ? `At least ${minLength} characters.` : undefined} error={fieldError}>
            <Textarea
              id="confirm-reason"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              rows={3}
              maxLength={1000}
              aria-invalid={Boolean(fieldError)}
              aria-describedby={fieldError ? "confirm-reason-error" : reasonRequired ? "confirm-reason-hint" : undefined}
            />
          </Field>
        ) : null}
        <InlineError message={error} />
      </div>
    </Modal>
  );
}
