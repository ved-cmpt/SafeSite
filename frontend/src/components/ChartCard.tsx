import { BarChart3, Table2 } from "lucide-react";
import { Link } from "react-router";
import { useId, useState, type ReactNode } from "react";

import { Card } from "@/components/ui";

/** Chart palette: validated categorical pair (see docs/design.md). Text never uses series colours. */
export const SERIES = { primary: "#257de0", secondary: "#00b894" } as const;
export const AXIS = { tick: "#566275", grid: "#e2e6ec" } as const;

/** `links` (optional, per row) turns the first cell into a link to the records counted. */
export type TableSpec = { columns: string[]; rows: (string | number)[][]; links?: (string | null)[] };

/** Every chart ships with an equivalent data table, one click away. */
export function ChartCard({ title, subtitle, table, children, legend, footer }: { title: string; subtitle?: string; table: TableSpec; children: ReactNode; legend?: ReactNode; footer?: ReactNode }) {
  const [asTable, setAsTable] = useState(false);
  const id = useId();
  return (
    <Card aria-labelledby={id} className="flex flex-col">
      <div className="flex items-start justify-between gap-3 px-4 pt-3.5">
        <div>
          <h2 id={id} className="text-sm font-semibold text-ink">
            {title}
          </h2>
          {subtitle ? <p className="text-xs text-muted">{subtitle}</p> : null}
        </div>
        <button
          type="button"
          onClick={() => setAsTable((v) => !v)}
          className="inline-flex h-7 shrink-0 items-center gap-1 rounded px-1.5 text-xs text-muted hover:bg-hover hover:text-ink"
          aria-pressed={asTable}
        >
          {asTable ? <BarChart3 className="size-3.5" aria-hidden /> : <Table2 className="size-3.5" aria-hidden />}
          {asTable ? "Chart" : "Table"}{" "}
          <span className="sr-only">view of {title}</span>
        </button>
      </div>
      {legend && !asTable ? <div className="flex flex-wrap gap-x-4 gap-y-1 px-4 pt-2 text-xs text-ink">{legend}</div> : null}
      <div className="flex-1 px-2 pt-2 pb-3">
        {asTable ? (
          <div className="max-h-72 overflow-auto px-2">
            <table className="w-full text-left text-[13px]">
              <caption className="sr-only">{title}</caption>
              <thead>
                <tr className="border-b border-line text-xs text-muted">
                  {table.columns.map((c, i) => (
                    <th key={c} scope="col" className={i === 0 ? "py-1.5 font-medium" : "py-1.5 text-right font-medium"}>
                      {c}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {table.rows.map((row, r) => (
                  <tr key={r} className="border-b border-line last:border-0">
                    {row.map((cell, i) =>
                      i === 0 ? (
                        <th key={i} scope="row" className="py-1.5 font-normal text-ink">
                          {table.links?.[r] ? (
                            <Link to={table.links[r]} className="text-link underline-offset-2 hover:underline">
                              {cell}
                            </Link>
                          ) : (
                            cell
                          )}
                        </th>
                      ) : (
                        <td key={i} className="py-1.5 text-right font-mono text-ink">
                          {cell}
                        </td>
                      ),
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div aria-hidden>{children}</div>
        )}
      </div>
      {footer ? <div className="pb-3">{footer}</div> : null}
    </Card>
  );
}

export function LegendItem({ color, children }: { color: string; children: ReactNode }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span className="size-2.5 rounded-[3px]" style={{ background: color }} />
      {children}
    </span>
  );
}

export function ChartTooltip({ active, payload, label }: { active?: boolean; payload?: { name?: string; value?: number | string; color?: string }[]; label?: string }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-md border border-line bg-surface px-2.5 py-2 text-xs shadow-pop">
      {label ? <p className="mb-1 font-medium text-ink">{label}</p> : null}
      {payload.map((p) => (
        <p key={p.name} className="flex items-center gap-1.5 text-ink">
          <span className="size-2 rounded-[2px]" style={{ background: p.color }} />
          {p.name}: <span className="font-mono font-semibold">{p.value}</span>
        </p>
      ))}
    </div>
  );
}
