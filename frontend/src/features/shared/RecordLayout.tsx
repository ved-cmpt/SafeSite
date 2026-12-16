import { ChevronLeft, Printer } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router";

import { ErrorState, Spinner, buttonClass } from "@/components/ui";
import { isApiError } from "@/lib/api";
import { NotFound } from "@/pages/NotFound";

/** Common frame for record detail pages: back link, reference, title, status and actions. */
export function RecordHeader({
  back,
  reference,
  title,
  badges,
  meta,
  actions,
  printPath,
  busy,
}: {
  back: { to: string; label: string };
  reference: string;
  title: string;
  badges: ReactNode;
  meta: ReactNode;
  actions?: ReactNode;
  printPath?: string;
  /** True while the record is refetching: actions wait for the latest version. */
  busy?: boolean;
}) {
  return (
    <div className="mb-5">
      <Link to={back.to} className="mb-3 inline-flex items-center gap-1 text-[13px] text-muted hover:text-ink">
        <ChevronLeft className="size-4" aria-hidden /> {back.label}
      </Link>
      <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <span className="ref-id text-[13px] font-semibold text-muted">{reference}</span>
            {badges}
          </div>
          <h1 className="mt-1.5 text-xl font-semibold break-words text-ink sm:text-[22px]">{title}</h1>
          <div className="mt-1 text-[13px] text-muted">{meta}</div>
        </div>
        <fieldset disabled={busy} aria-busy={busy || undefined} className="flex flex-wrap items-center gap-2 lg:justify-end">
          <legend className="sr-only">Record actions</legend>
          {actions}
          {printPath ? (
            <Link to={printPath} className={buttonClass("ghost", "md")} aria-label="Print view" title="Print view">
              <Printer className="size-4" aria-hidden />
            </Link>
          ) : null}
        </fieldset>
      </div>
    </div>
  );
}

export function RecordState({ query, children }: { query: { isPending: boolean; isError: boolean; error: unknown; refetch: () => unknown }; children: () => ReactNode }) {
  if (query.isPending) return <Spinner />;
  if (query.isError) {
    if (isApiError(query.error) && query.error.status === 404) return <NotFound inApp />;
    return <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
  }
  return <>{children()}</>;
}

export function Notice({ tone = "warn", children }: { tone?: "warn" | "info"; children: ReactNode }) {
  return (
    <div
      role="note"
      className={
        tone === "warn"
          ? "mb-4 rounded-md border border-[#f1dea0] bg-warn-bg px-3.5 py-2.5 text-[13px] text-warn"
          : "mb-4 rounded-md border border-[#c9d7f7] bg-info-bg px-3.5 py-2.5 text-[13px] text-info"
      }
    >
      {children}
    </div>
  );
}
