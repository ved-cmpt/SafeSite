import clsx from "clsx";
import { AlertTriangle, Inbox, Loader2, RotateCw } from "lucide-react";
import { cloneElement, forwardRef, isValidElement, type ButtonHTMLAttributes, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from "react";
import { Link, type LinkProps } from "react-router";

import { STATUS_LABELS, label } from "@/lib/labels";

type Variant = "primary" | "secondary" | "ghost" | "danger" | "dark";
type Size = "sm" | "md" | "lg";

const variants: Record<Variant, string> = {
  primary: "bg-signal text-navy-900 hover:bg-signal-hover border border-transparent font-semibold",
  secondary: "bg-surface text-ink border border-line-strong hover:bg-hover",
  ghost: "bg-transparent text-ink border border-transparent hover:bg-hover",
  danger: "bg-surface text-danger border border-line-strong hover:bg-danger-bg",
  dark: "bg-navy-900 text-white border border-transparent hover:bg-navy-800",
};
const sizes: Record<Size, string> = {
  sm: "h-8 px-2.5 text-[13px] gap-1.5",
  md: "h-9 px-3.5 text-sm gap-2",
  lg: "h-12 px-5 text-base gap-2",
};

export function buttonClass(variant: Variant = "secondary", size: Size = "md", extra?: string) {
  return clsx(
    "inline-flex items-center justify-center rounded-md font-medium whitespace-nowrap transition-colors disabled:opacity-50 disabled:pointer-events-none select-none",
    variants[variant],
    sizes[size],
    extra,
  );
}

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; size?: Size; loading?: boolean };

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = "secondary", size = "md", loading, className, children, disabled, type = "button", ...rest },
  ref,
) {
  return (
    <button ref={ref} type={type} className={buttonClass(variant, size, className)} disabled={disabled || loading} aria-busy={loading || undefined} {...rest}>
      {loading ? <Loader2 className="size-4 animate-spin" aria-hidden /> : null}
      {children}
    </button>
  );
});

export function LinkButton({ variant = "secondary", size = "md", className, ...rest }: LinkProps & { variant?: Variant; size?: Size }) {
  return <Link className={buttonClass(variant, size, className)} {...rest} />;
}

export function Card({ className, children, as: As = "section", ...rest }: { className?: string; children: ReactNode; as?: "section" | "div" | "article" } & Record<string, unknown>) {
  return (
    <As className={clsx("rounded-lg border border-line bg-surface shadow-card", className)} {...rest}>
      {children}
    </As>
  );
}

export function CardHeader({ title, actions, id }: { title: ReactNode; actions?: ReactNode; id?: string }) {
  return (
    <div className="flex items-center justify-between gap-3 border-b border-line px-4 py-3">
      <h2 id={id} className="text-sm font-semibold text-ink">
        {title}
      </h2>
      {actions}
    </div>
  );
}

export function PageHeader({ title, meta, actions }: { title: ReactNode; meta?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        <h1 className="text-xl font-semibold text-ink sm:text-[22px]">{title}</h1>
        {meta ? <div className="mt-1 text-[13px] text-muted">{meta}</div> : null}
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
    </div>
  );
}

const tones = {
  neutral: "bg-hover text-ink border-line",
  info: "bg-info-bg text-info border-[#c9d7f7]",
  warn: "bg-warn-bg text-warn border-[#f1dea0]",
  ok: "bg-ok-bg text-ok border-[#bfe0cc]",
  danger: "bg-danger-bg text-danger border-[#f5c4bf]",
  dark: "bg-navy-900 text-white border-navy-900",
} as const;
export type Tone = keyof typeof tones;

export function Badge({ tone = "neutral", children, className }: { tone?: Tone; children: ReactNode; className?: string }) {
  return (
    <span className={clsx("inline-flex h-[22px] items-center gap-1 rounded-sm border px-1.5 text-xs font-medium whitespace-nowrap", tones[tone], className)}>
      {children}
    </span>
  );
}

const STATUS_TONES: Record<string, Tone> = {
  draft: "neutral",
  submitted: "info",
  under_review: "info",
  investigation: "info",
  scheduled: "neutral",
  action_required: "warn",
  in_progress: "warn",
  open: "warn",
  monitored: "neutral",
  ready_for_review: "info",
  verification: "info",
  reviewed: "info",
  closed: "ok",
  verified: "ok",
  voided: "neutral",
  canceled: "neutral",
};

export function StatusBadge({ status, kind }: { status: string; kind?: "action" }) {
  const text = kind === "action" && status === "submitted" ? "Awaiting verification" : label(STATUS_LABELS, status);
  return <Badge tone={STATUS_TONES[status] ?? "neutral"}>{text}</Badge>;
}

export function Spinner({ label: text = "Loading" }: { label?: string }) {
  return (
    <div role="status" className="flex items-center gap-2 py-10 text-muted justify-center">
      <Loader2 className="size-4 animate-spin" aria-hidden />
      <span>{text}…</span>
    </div>
  );
}

export function Skeleton({ rows = 5 }: { rows?: number }) {
  return (
    <div role="status" aria-label="Loading" className="space-y-2 p-4">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="h-9 animate-pulse rounded bg-hover" />
      ))}
    </div>
  );
}

export function EmptyState({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center px-6 py-12 text-center">
      <Inbox className="mb-3 size-7 text-subtle" aria-hidden />
      <p className="font-medium text-ink">{title}</p>
      {children ? <p className="mt-1 max-w-sm text-[13px] text-muted">{children}</p> : null}
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const message = error instanceof Error ? error.message : "Something went wrong.";
  return (
    <div role="alert" className="flex flex-col items-center px-6 py-10 text-center">
      <AlertTriangle className="mb-3 size-6 text-danger" aria-hidden />
      <p className="font-medium text-ink">Couldn't load this</p>
      <p className="mt-1 max-w-sm text-[13px] text-muted">{message}</p>
      {onRetry ? (
        <Button className="mt-4" size="sm" onClick={onRetry}>
          <RotateCw className="size-3.5" aria-hidden /> Try again
        </Button>
      ) : null}
    </div>
  );
}

export function InlineError({ message }: { message?: string | null }) {
  if (!message) return null;
  return (
    <div role="alert" className="flex items-start gap-2 rounded-md border border-[#f5c4bf] bg-danger-bg px-3 py-2 text-[13px] text-danger">
      <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden />
      <span>{message}</span>
    </div>
  );
}

// ---------------------------------------------------------------- form fields

const control =
  "w-full rounded-md border border-line-strong bg-surface px-3 text-[14px] text-ink placeholder:text-subtle hover:border-navy-300 aria-[invalid=true]:border-danger disabled:bg-hover disabled:text-muted";

export function Field({ id, label: text, hint, error, required, children, className }: {
  id: string;
  label: ReactNode;
  hint?: ReactNode;
  error?: string;
  required?: boolean;
  children: ReactNode;
  className?: string;
}) {
  return (
    <div className={clsx("flex flex-col gap-1.5", className)}>
      <label htmlFor={id} className="text-[13px] font-medium text-ink">
        {text}
        {required ? <span className="text-danger" aria-hidden> *</span> : <span className="font-normal text-subtle"> (optional)</span>}
      </label>
      {describe(children, hint && !error ? `${id}-hint` : error ? `${id}-error` : undefined, Boolean(error))}
      {hint && !error ? (
        <p id={`${id}-hint`} className="text-xs text-muted">
          {hint}
        </p>
      ) : null}
      {error ? (
        <p id={`${id}-error`} className="text-xs font-medium text-danger">
          {error}
        </p>
      ) : null}
    </div>
  );
}

/** Link a control to its visible hint or error text, and mark it invalid while an error shows. */
function describe(child: ReactNode, describedBy: string | undefined, invalid: boolean): ReactNode {
  if (!isValidElement<Record<string, unknown>>(child)) return child;
  const props = child.props;
  return cloneElement(child, {
    "aria-describedby": describedBy ?? props["aria-describedby"],
    "aria-invalid": invalid ? true : props["aria-invalid"],
  });
}

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(function Input({ className, ...rest }, ref) {
  return <input ref={ref} className={clsx(control, "h-10 sm:h-9", className)} {...rest} />;
});

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement>>(function Textarea({ className, rows = 3, ...rest }, ref) {
  return <textarea ref={ref} rows={rows} className={clsx(control, "py-2 leading-snug", className)} {...rest} />;
});

export const Select = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement>>(function Select({ className, children, ...rest }, ref) {
  return (
    <select ref={ref} className={clsx(control, "h-10 pr-8 sm:h-9", className)} {...rest}>
      {children}
    </select>
  );
});

export function KeyValue({ items }: { items: [ReactNode, ReactNode][] }) {
  return (
    <dl className="grid grid-cols-[minmax(110px,auto)_1fr] gap-x-4 gap-y-2 text-[13px]">
      {items.map(([k, v], i) => (
        <div key={i} className="contents">
          <dt className="text-muted">{k}</dt>
          <dd className="min-w-0 break-words text-ink">{v || "—"}</dd>
        </div>
      ))}
    </dl>
  );
}

export function RefId({ children }: { children: ReactNode }) {
  return <span className="ref-id text-muted">{children}</span>;
}

export function Prose({ children }: { children: string }) {
  if (!children) return <span className="text-subtle">—</span>;
  return <p className="whitespace-pre-line text-[14px] leading-relaxed text-ink">{children}</p>;
}
