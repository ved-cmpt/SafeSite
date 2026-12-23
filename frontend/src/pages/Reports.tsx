import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { useMemo } from "react";

import { useMe, useSiteFilter } from "@/app/session";
import { Pagination } from "@/components/DataList";
import { Card, EmptyState, ErrorState, Field, Input, PageHeader, Skeleton, buttonClass } from "@/components/ui";
import { SearchBox, Segments, Toolbar, useListState } from "@/features/shared/listing";
import { api, downloadUrl } from "@/lib/api";
import { formatDateTime, getTimeZone, localToday } from "@/lib/format";
import { BAND_LABELS, HAZARD_CATEGORIES, INCIDENT_KINDS, PRIORITIES, STATUS_LABELS, label } from "@/lib/labels";
import type { Report } from "@/lib/types";

const REPORTS: [string, string][] = [
  ["hazards", "Hazards"],
  ["incidents", "Incidents"],
  ["actions", "Actions"],
  ["inspections", "Inspections"],
];

/** The preview shows readable labels; the CSV keeps the raw values for spreadsheets. */
const COLUMN_LABELS: Record<string, Record<string, string>> = {
  Category: HAZARD_CATEGORIES,
  Status: STATUS_LABELS,
  Type: INCIDENT_KINDS,
  Priority: PRIORITIES,
  "Latest risk band": { ...BAND_LABELS, unassessed: "Unassessed" },
  "Rating review": { proposed: "Proposed", reviewed: "Reviewed" },
};

function displayCell(column: string | undefined, cell: unknown): string {
  if (typeof cell === "boolean") return cell ? "Yes" : "No";
  const map = column ? COLUMN_LABELS[column] : undefined;
  return map && typeof cell === "string" && cell ? label(map, cell) : String(cell ?? "");
}

export default function Reports() {
  const me = useMe();
  const { siteId } = useSiteFilter();
  const list = useListState({ report: "hazards", from: localToday(-89), to: localToday() });
  const key = list.get("report");
  const query = useMemo(
    () => ({ site_id: siteId, from: list.get("from"), to: list.get("to"), status: list.get("status"), q: list.get("q"), page: list.page, page_size: 50 }),
    [siteId, list],
  );
  const q = useQuery({ queryKey: ["report", key, query], queryFn: () => api<Report>(`/reports/${key}`, { query }), placeholderData: keepPreviousData });
  const exportQuery = { ...query, page: undefined, page_size: undefined };

  if (!me.permissions.analytics) return <EmptyState title="Reports are for supervisors, HSE and administrators" />;

  return (
    <>
      <PageHeader
        title="Reports"
        meta={`Dates are ${getTimeZone().replace("_", " ")} calendar days, end date inclusive. Exports carry the same filters and a synthetic-data label.`}
        actions={
          <a href={downloadUrl(`/exports/${key}`, exportQuery)} className={buttonClass("primary")} download>
            <Download className="size-4" aria-hidden /> Export CSV
          </a>
        }
      />
      <Card>
        <Toolbar>
          <div className="-mx-1 overflow-x-auto px-1">
            <Segments label="Report" value={key} onChange={(v) => list.set({ report: v, status: null })} options={REPORTS} />
          </div>
          <div className="flex gap-2">
            <Field id="r-from" label="From" required className="w-36">
              <Input id="r-from" type="date" value={list.get("from")} max={list.get("to")} onChange={(e) => e.target.value && list.set({ from: e.target.value })} />
            </Field>
            <Field id="r-to" label="To" required className="w-36">
              <Input id="r-to" type="date" value={list.get("to")} min={list.get("from")} onChange={(e) => e.target.value && list.set({ to: e.target.value })} />
            </Field>
          </div>
          <Segments
            label="Status"
            value={list.get("status")}
            onChange={(v) => list.set({ status: v })}
            options={[
              ["", "All"],
              ["open", "Open"],
            ]}
          />
          <SearchBox value={list.get("q")} onChange={(v) => list.set({ q: v })} placeholder="Search" />
        </Toolbar>
        {q.isPending ? <Skeleton rows={8} /> : null}
        {q.isError ? <ErrorState error={q.error} onRetry={() => void q.refetch()} /> : null}
        {q.data ? (
          <>
            <p className="border-b border-line px-4 py-2 text-xs text-muted">
              {q.data.title} · {q.data.total} rows · date basis: {q.data.date_basis} · generated {formatDateTime(q.data.generated_at)} · synthetic demo data
            </p>
            {q.data.rows.length === 0 ? (
              <EmptyState title="No rows for these filters" />
            ) : (
              <div
                className={q.isPlaceholderData ? "overflow-x-auto opacity-60" : "overflow-x-auto"}
                tabIndex={0}
                role="region"
                aria-label={`${q.data.title} table, scrolls horizontally`}
              >
                <table className="w-full text-left text-[12.5px] whitespace-nowrap">
                  <caption className="sr-only">{q.data.title}</caption>
                  <thead>
                    <tr className="border-b border-line text-xs text-muted">
                      {q.data.columns.map((c) => (
                        <th key={c} scope="col" className="px-3 py-2 font-medium first:pl-4">
                          {c}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {q.data.rows.map((row, i) => (
                      <tr key={i} className="border-b border-line last:border-0 hover:bg-hover">
                        {row.map((cell, j) => (
                          <td key={j} className={j === 0 ? "ref-id px-3 py-1.5 pl-4 font-semibold" : "max-w-[280px] truncate px-3 py-1.5"} title={displayCell(q.data.columns[j], cell)}>
                            {displayCell(q.data.columns[j], cell)}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            <Pagination page={q.data.page} pageSize={q.data.page_size} total={q.data.total} onPage={(p) => list.set({ page: String(p) })} />
          </>
        ) : null}
      </Card>
    </>
  );
}
