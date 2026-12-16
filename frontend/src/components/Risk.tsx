import clsx from "clsx";

import { BAND_LABELS, LIKELIHOOD, SEVERITY, bandFor } from "@/lib/labels";
import type { Band } from "@/lib/types";

const bandStyle: Record<Band, string> = {
  low: "text-risk-low bg-risk-low-bg border-[#bfe0cc]",
  moderate: "text-risk-moderate bg-risk-moderate-bg border-[#f1dea0]",
  high: "text-risk-high bg-risk-high-bg border-[#f7cdb0]",
  critical: "text-risk-critical bg-risk-critical-bg border-[#f5c4bf]",
};

/** Sign-like shapes so risk never relies on colour alone. */
export function RiskShape({ band, className }: { band: Band; className?: string }) {
  const cls = clsx("shrink-0", className ?? "size-3.5");
  if (band === "low") {
    return (
      <svg viewBox="0 0 16 16" className={cls} aria-hidden>
        <circle cx="8" cy="8" r="6" fill="none" stroke="currentColor" strokeWidth="2" />
      </svg>
    );
  }
  if (band === "moderate") {
    return (
      <svg viewBox="0 0 16 16" className={cls} aria-hidden>
        <path d="M8 2.2 14.3 13.5H1.7Z" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" />
      </svg>
    );
  }
  if (band === "high") {
    return (
      <svg viewBox="0 0 16 16" className={cls} aria-hidden>
        <path d="M8 1.8 14.6 13.8H1.4Z" fill="currentColor" stroke="currentColor" strokeWidth="1" strokeLinejoin="round" />
        <path d="M8 6v3.6" stroke="white" strokeWidth="1.6" strokeLinecap="round" />
        <circle cx="8" cy="11.6" r="0.9" fill="white" />
      </svg>
    );
  }
  return (
    <svg viewBox="0 0 16 16" className={cls} aria-hidden>
      <path d="M5.3 1.5h5.4l3.8 3.8v5.4l-3.8 3.8H5.3l-3.8-3.8V5.3Z" fill="currentColor" />
      <path d="M5.4 8h5.2" stroke="white" strokeWidth="1.8" strokeLinecap="round" />
    </svg>
  );
}

export function RiskChip({ band, score, pending, size = "md" }: { band: Band | null | undefined; score?: number; pending?: boolean; size?: "sm" | "md" }) {
  if (!band) {
    return (
      <span className="inline-flex h-[22px] items-center gap-1 rounded-sm border border-dashed border-line-strong px-1.5 text-xs text-muted">
        Not rated
      </span>
    );
  }
  return (
    <span
      className={clsx(
        "inline-flex items-center gap-1 rounded-sm border font-semibold whitespace-nowrap",
        size === "sm" ? "h-[22px] px-1.5 text-xs" : "h-6 px-2 text-xs",
        bandStyle[band],
      )}
      title={pending ? "Proposed rating awaiting HSE review" : undefined}
    >
      <RiskShape band={band} />
      {BAND_LABELS[band]}
      {score !== undefined ? <span className="font-mono font-medium opacity-80">{score}</span> : null}
      {pending ? <span className="font-normal">· needs review</span> : null}
    </span>
  );
}

const cellTone: Record<Band, string> = {
  low: "bg-risk-low-bg text-risk-low",
  moderate: "bg-risk-moderate-bg text-risk-moderate",
  high: "bg-risk-high-bg text-risk-high",
  critical: "bg-risk-critical-bg text-risk-critical",
};

/**
 * Illustrative 5x5 matrix. Rows are likelihood (5 at the top), columns are severity.
 * With onPick it becomes a keyboard-accessible grid of radio-like buttons.
 */
export function RiskMatrix({
  likelihood,
  severity,
  onPick,
  compact,
}: {
  likelihood?: number | null;
  severity?: number | null;
  onPick?: (likelihood: number, severity: number) => void;
  compact?: boolean;
}) {
  const rows = [5, 4, 3, 2, 1];
  const cols = [1, 2, 3, 4, 5];
  return (
    <div className="overflow-x-auto">
      <table className="border-separate border-spacing-[3px] text-center" aria-label="Illustrative 5 by 5 risk matrix: likelihood by severity">
        <thead>
          <tr>
            <th scope="col" className="text-[11px] font-medium text-muted">
              <span className="sr-only">Likelihood</span>
            </th>
            {cols.map((s) => (
              <th key={s} scope="col" className={clsx("px-1 text-[11px] font-medium text-muted", compact ? "w-9" : "w-16")}>
                {compact ? s : SEVERITY[s - 1]}
                {!compact ? <span className="block font-mono text-[10px] text-subtle">{s}</span> : null}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((l) => (
            <tr key={l}>
              <th scope="row" className="pr-1 text-right text-[11px] font-medium whitespace-nowrap text-muted">
                {compact ? l : `${LIKELIHOOD[l - 1]} · ${l}`}
              </th>
              {cols.map((s) => {
                const score = l * s;
                const band = bandFor(score);
                const selected = likelihood === l && severity === s;
                const content = (
                  <>
                    <span className="font-mono text-[12px] font-semibold">{score}</span>
                    {selected ? <span className="sr-only"> (selected)</span> : null}
                  </>
                );
                return (
                  <td key={s} className="p-0">
                    {onPick ? (
                      <button
                        type="button"
                        onClick={() => onPick(l, s)}
                        aria-pressed={selected}
                        aria-label={`Likelihood ${l} ${LIKELIHOOD[l - 1]}, severity ${s} ${SEVERITY[s - 1]}, score ${score}, ${band}`}
                        className={clsx(
                          "flex h-9 w-full items-center justify-center rounded-sm border-2 transition-colors",
                          cellTone[band],
                          selected ? "border-navy-900 ring-2 ring-navy-900/20" : "border-transparent hover:border-navy-300",
                        )}
                      >
                        {content}
                      </button>
                    ) : (
                      <div
                        className={clsx(
                          "flex items-center justify-center rounded-sm border-2",
                          compact ? "h-7" : "h-8",
                          cellTone[band],
                          selected ? "border-navy-900" : "border-transparent",
                        )}
                      >
                        {content}
                      </div>
                    )}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-1 text-[11px] text-muted">Rows: likelihood · Columns: severity · Illustrative matrix, not an authoritative method.</p>
    </div>
  );
}
