import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Download, Plus } from "lucide-react";
import { Link } from "react-router";

import { useMe } from "@/app/session";
import { DataList, Pagination } from "@/components/DataList";
import { RiskChip } from "@/components/Risk";
import { Card, EmptyState, ErrorState, LinkButton, PageHeader, RefId, Skeleton, StatusBadge, buttonClass } from "@/components/ui";
import { DateRange, FilterSelect, ScopeNote, SearchBox, Segments, Toolbar, useListState } from "@/features/shared/listing";
import { api, downloadUrl } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { BAND_LABELS, HAZARD_CATEGORIES, STATUS_LABELS, label } from "@/lib/labels";
import type { Hazard, Page } from "@/lib/types";

const STATUSES = ["draft", "submitted", "under_review", "action_required", "monitored", "ready_for_review", "closed", "voided"];

export default function HazardList() {
  const me = useMe();
  const list = useListState({ status: "open" });
  const keys = ["status", "q", "category", "risk_band", "mine", "sort", "from", "to"];
  const query = list.query(keys);
  const q = useQuery({
    queryKey: ["hazards", query],
    queryFn: () => api<Page<Hazard>>("/hazards", { query }),
    placeholderData: keepPreviousData,
  });
  const status = list.get("status");
  const filtered = Boolean(list.get("q") || list.get("category") || list.get("risk_band") || list.get("mine") || list.get("from") || list.get("to"));

  return (
    <>
      <PageHeader
        title="Hazard register"
        meta={q.data ? `${q.data.total} ${q.data.total === 1 ? "hazard" : "hazards"}` : " "}
        actions={
          <>
            {me.permissions.export ? (
              <a href={downloadUrl("/exports/hazards", query)} className={buttonClass("secondary", "md")} download>
                <Download className="size-4" aria-hidden /> Export CSV
              </a>
            ) : null}
            {me.permissions.report ? (
              <LinkButton to="/app/hazards/new" variant="primary" className="max-md:hidden">
                <Plus className="size-4" aria-hidden /> Report hazard
              </LinkButton>
            ) : null}
          </>
        }
      />
      <Card>
        <Toolbar
          active={filtered}
          onClear={() => list.set({ q: null, category: null, risk_band: null, mine: null, from: null, to: null })}
          more={
            <>
              <FilterSelect label="Category" value={list.get("category")} onChange={(v) => list.set({ category: v })} options={Object.entries(HAZARD_CATEGORIES)} />
              <FilterSelect label="Risk" value={list.get("risk_band")} onChange={(v) => list.set({ risk_band: v })} options={[...Object.entries(BAND_LABELS), ["unassessed", "Unassessed"]]} />
              <FilterSelect
                label="Stage"
                value={STATUSES.includes(status) ? status : ""}
                onChange={(v) => list.set({ status: v || "open" })}
                options={STATUSES.map((s) => [s, label(STATUS_LABELS, s)])}
                allLabel="Any"
              />
              <DateRange basis="Observed" from={list.get("from")} to={list.get("to")} onChange={(v) => list.set(v)} />
            </>
          }
        >
          <div className="-mx-1 overflow-x-auto px-1">
            <Segments
              label="Status"
              value={["open", "", "closed"].includes(status) ? status : "custom"}
              onChange={(v) => list.set({ status: v })}
              options={[
                ["open", "Open"],
                ["closed", "Closed"],
                ["", "All"],
              ]}
            />
          </div>
          <SearchBox value={list.get("q")} onChange={(v) => list.set({ q: v })} placeholder="Search reference, title, location" />
        </Toolbar>
        <ScopeNote scope={status} onClear={() => list.set({ status: "open" })} />
        {q.isPending ? <Skeleton rows={8} /> : null}
        {q.isError ? <ErrorState error={q.error} onRetry={() => void q.refetch()} /> : null}
        {q.data && q.data.items.length === 0 ? (
          <EmptyState title={filtered ? "No hazards match these filters" : "No hazards here"}>
            {filtered ? "Try clearing a filter." : me.permissions.report ? "Report the first one from the button above." : "Nothing has been reported for your sites yet."}
          </EmptyState>
        ) : null}
        {q.data && q.data.items.length > 0 ? (
          <div className={q.isPlaceholderData ? "opacity-60" : undefined}>
            <DataList
              caption="Hazards"
              rows={q.data.items}
              href={(h) => `/app/hazards/${h.id}`}
              columns={[
                { key: "ref", header: "Ref", className: "w-[100px]", cell: (h) => <Link to={`/app/hazards/${h.id}`} className="ref-id font-semibold text-ink hover:underline">{h.reference}</Link> },
                { key: "title", header: "Hazard", cell: (h) => <span className="line-clamp-1 text-ink">{h.title}</span> },
                { key: "site", header: "Site", wide: true, className: "w-[190px]", cell: (h) => <span className="line-clamp-1 text-muted">{h.site.name}</span> },
                { key: "cat", header: "Category", className: "w-[110px]", cell: (h) => <span className="text-muted">{label(HAZARD_CATEGORIES, h.category)}</span> },
                { key: "risk", header: "Risk", className: "w-[130px]", cell: (h) => <RiskChip size="sm" band={h.risk?.band} score={h.risk?.score} /> },
                { key: "status", header: "Status", className: "w-[140px]", cell: (h) => <StatusBadge status={h.status} /> },
                { key: "actions", header: "Open actions", wide: true, className: "w-[100px] text-right", cell: (h) => <span className="font-mono text-muted">{h.open_actions || "—"}</span> },
                { key: "date", header: "Observed", className: "w-[110px]", cell: (h) => <span className="text-muted">{formatDate(h.observed_at)}</span> },
              ]}
              card={(h) => (
                <Link to={`/app/hazards/${h.id}`} className="block px-4 py-3 active:bg-hover">
                  <div className="flex items-center justify-between gap-2">
                    <RefId>{h.reference}</RefId>
                    <StatusBadge status={h.status} />
                  </div>
                  <p className="mt-1 text-[14px] font-medium text-ink">{h.title}</p>
                  <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-muted">
                    <RiskChip size="sm" band={h.risk?.band} score={h.risk?.score} />
                    <span>{h.site.name}</span>
                    <span>· {formatDate(h.observed_at)}</span>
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
