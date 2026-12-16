import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { Link } from "react-router";

import { useMe } from "@/app/session";
import { DataList, Pagination } from "@/components/DataList";
import { Card, EmptyState, ErrorState, PageHeader, RefId, Skeleton, StatusBadge, buttonClass } from "@/components/ui";
import { FilterSelect, SearchBox, Segments, Toolbar, useListState } from "@/features/shared/listing";
import { api, downloadUrl } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { PRIORITIES, label } from "@/lib/labels";
import type { Action, Page } from "@/lib/types";

export function DueCell({ a }: { a: Pick<Action, "due_date" | "is_overdue" | "days_overdue"> }) {
  if (a.is_overdue) {
    return (
      <span className="font-semibold text-danger">
        {formatDate(a.due_date)}
        <span className="block text-[11.5px] font-medium">{a.days_overdue} {a.days_overdue === 1 ? "day" : "days"} overdue</span>
      </span>
    );
  }
  return <span className="text-muted">{formatDate(a.due_date)}</span>;
}

const VIEWS: [string, string][] = [
  ["open", "Open"],
  ["overdue", "Overdue"],
  ["submitted", "To verify"],
  ["terminal", "Done"],
  ["all", "All"],
];

export default function ActionList() {
  const me = useMe();
  const isWorker = me.user.role === "worker";
  const list = useListState({ view: "open" });
  const view = list.get("view");
  const base = list.query(["q", "priority", "source_type", "mine", "sort"]);
  const query: Record<string, string | number | boolean> = { sort: "due_date", ...base };
  if (view === "overdue") query.overdue = true;
  else if (view === "all") query.status = "";
  else query.status = view;
  if (list.get("status")) query.status = list.get("status");
  const q = useQuery({ queryKey: ["actions", query], queryFn: () => api<Page<Action>>("/actions", { query }), placeholderData: keepPreviousData });
  const filtered = Boolean(list.get("q") || list.get("priority") || list.get("source_type") || list.get("mine"));

  return (
    <>
      <PageHeader
        title={isWorker ? "My actions" : "Corrective actions"}
        meta={q.data ? `${q.data.total} ${q.data.total === 1 ? "action" : "actions"}` : " "}
        actions={
          me.permissions.export ? (
            <a href={downloadUrl("/exports/actions", query)} className={buttonClass("secondary")} download>
              <Download className="size-4" aria-hidden /> Export CSV
            </a>
          ) : null
        }
      />
      <Card>
        <Toolbar
          active={filtered}
          onClear={() => list.set({ q: null, priority: null, source_type: null, mine: null })}
          more={
            <>
              <FilterSelect label="Priority" value={list.get("priority")} onChange={(v) => list.set({ priority: v })} options={Object.entries(PRIORITIES)} />
              <FilterSelect
                label="Source"
                value={list.get("source_type")}
                onChange={(v) => list.set({ source_type: v })}
                options={[
                  ["hazard", "Hazard"],
                  ["incident", "Incident"],
                  ["inspection", "Inspection"],
                ]}
              />
              {!isWorker ? (
                <label className="flex items-center gap-2 text-[13px] text-ink">
                  <input type="checkbox" className="size-4 accent-navy-900" checked={list.get("mine") === "true"} onChange={(e) => list.set({ mine: e.target.checked ? "true" : null })} />
                  Assigned to me
                </label>
              ) : null}
            </>
          }
        >
          <div className="-mx-1 overflow-x-auto px-1">
            <Segments label="View" value={list.get("status") ? "" : view} onChange={(v) => list.set({ view: v, status: null })} options={VIEWS} />
          </div>
          <SearchBox value={list.get("q")} onChange={(v) => list.set({ q: v })} placeholder="Search reference or title" />
        </Toolbar>
        {q.isPending ? <Skeleton rows={8} /> : null}
        {q.isError ? <ErrorState error={q.error} onRetry={() => void q.refetch()} /> : null}
        {q.data && q.data.items.length === 0 ? <EmptyState title={view === "overdue" ? "Nothing overdue" : "No actions here"}>{isWorker ? "Actions assigned to you will appear here." : "Try another view."}</EmptyState> : null}
        {q.data && q.data.items.length > 0 ? (
          <div className={q.isPlaceholderData ? "opacity-60" : undefined}>
            <DataList
              caption="Corrective actions"
              rows={q.data.items}
              href={(a) => `/app/actions/${a.id}`}
              columns={[
                { key: "ref", header: "Ref", className: "w-[100px]", cell: (a) => <Link to={`/app/actions/${a.id}`} className="ref-id font-semibold text-ink hover:underline">{a.reference}</Link> },
                { key: "title", header: "Action", cell: (a) => <span className="line-clamp-1">{a.title}</span> },
                { key: "source", header: "Source", className: "w-[110px]", cell: (a) => <span className="ref-id text-muted">{a.source.reference}</span> },
                { key: "owner", header: "Owner", className: "w-[150px]", cell: (a) => <span className="line-clamp-1 text-muted">{a.owner.name}</span> },
                { key: "priority", header: "Priority", wide: true, className: "w-[90px]", cell: (a) => <span className={a.priority === "urgent" || a.priority === "high" ? "font-medium text-ink" : "text-muted"}>{label(PRIORITIES, a.priority)}</span> },
                { key: "due", header: "Due", className: "w-[130px]", cell: (a) => <DueCell a={a} /> },
                { key: "status", header: "Status", className: "w-[170px]", cell: (a) => <StatusBadge status={a.status} kind="action" /> },
              ]}
              card={(a) => (
                <Link to={`/app/actions/${a.id}`} className="block px-4 py-3 active:bg-hover">
                  <div className="flex items-center justify-between gap-2">
                    <RefId>{a.reference}</RefId>
                    <StatusBadge status={a.status} kind="action" />
                  </div>
                  <p className="mt-1 text-[14px] font-medium text-ink">{a.title}</p>
                  <div className="mt-1 flex flex-wrap gap-x-2 text-xs text-muted">
                    <span>{a.owner.name}</span>
                    <span className={a.is_overdue ? "font-semibold text-danger" : undefined}>
                      · {a.is_overdue ? `${a.days_overdue}d overdue` : `Due ${formatDate(a.due_date)}`}
                    </span>
                    <span className="ref-id">· {a.source.reference}</span>
                  </div>
                </Link>
              )}
            />
            <Pagination page={q.data.page} pageSize={q.data.page_size} total={q.data.total} onPage={(p) => list.set({ page: String(p) })} />
          </div>
        ) : null}
      </Card>
    </>
  );
}
