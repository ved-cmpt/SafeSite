import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Download, Plus } from "lucide-react";
import { Link } from "react-router";

import { useMe } from "@/app/session";
import { DataList, Pagination } from "@/components/DataList";
import { RiskChip } from "@/components/Risk";
import { Badge, Card, EmptyState, ErrorState, LinkButton, PageHeader, RefId, Skeleton, StatusBadge, buttonClass } from "@/components/ui";
import { DateRange, FilterSelect, ScopeNote, SearchBox, Segments, Toolbar, useListState } from "@/features/shared/listing";
import { api, downloadUrl } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { BAND_LABELS, INCIDENT_KINDS, label } from "@/lib/labels";
import type { Incident, Page } from "@/lib/types";

export default function IncidentList() {
  const me = useMe();
  const list = useListState({ status: "open" });
  const query = list.query(["status", "q", "kind", "risk_band", "mine", "from", "to", "date_basis"]);
  const q = useQuery({ queryKey: ["incidents", query], queryFn: () => api<Page<Incident>>("/incidents", { query }), placeholderData: keepPreviousData });
  const filtered = Boolean(list.get("q") || list.get("kind") || list.get("risk_band") || list.get("from") || list.get("to"));
  const status = list.get("status");
  const basis = list.get("date_basis") === "reported" ? "Reported" : "Occurred";

  return (
    <>
      <PageHeader
        title="Incidents & near misses"
        meta={q.data ? `${q.data.total} records` : " "}
        actions={
          <>
            {me.permissions.export ? (
              <a href={downloadUrl("/exports/incidents", query)} className={buttonClass("secondary")} download>
                <Download className="size-4" aria-hidden /> Export CSV
              </a>
            ) : null}
            {me.permissions.report ? (
              <LinkButton to="/app/incidents/new" variant="primary">
                <Plus className="size-4" aria-hidden /> Report incident
              </LinkButton>
            ) : null}
          </>
        }
      />
      <Card>
        <Toolbar
          active={filtered}
          onClear={() => list.set({ q: null, kind: null, risk_band: null, from: null, to: null, date_basis: null })}
          more={
            <>
              <FilterSelect label="Type" value={list.get("kind")} onChange={(v) => list.set({ kind: v })} options={Object.entries(INCIDENT_KINDS)} />
              <FilterSelect label="Potential" value={list.get("risk_band")} onChange={(v) => list.set({ risk_band: v })} options={[...Object.entries(BAND_LABELS), ["unassessed", "Unassessed"]]} />
              <FilterSelect
                label="Dates"
                value={list.get("date_basis")}
                onChange={(v) => list.set({ date_basis: v })}
                options={[["reported", "Date reported"]]}
                allLabel="Date occurred"
              />
              <DateRange basis={basis} from={list.get("from")} to={list.get("to")} onChange={(v) => list.set(v)} />
            </>
          }
        >
          <Segments
            label="Status"
            value={["open", "closed", ""].includes(status) ? status : "custom"}
            onChange={(v) => list.set({ status: v })}
            options={[
              ["open", "Open"],
              ["closed", "Closed"],
              ["", "All"],
            ]}
          />
          <SearchBox value={list.get("q")} onChange={(v) => list.set({ q: v })} placeholder="Search reference, title, location" />
        </Toolbar>
        <ScopeNote scope={status} onClear={() => list.set({ status: "open" })} />
        {q.isPending ? <Skeleton rows={8} /> : null}
        {q.isError ? <ErrorState error={q.error} onRetry={() => void q.refetch()} /> : null}
        {q.data && q.data.items.length === 0 ? <EmptyState title="No incidents match">Near misses count too: they are the cheapest lessons.</EmptyState> : null}
        {q.data && q.data.items.length > 0 ? (
          <div className={q.isPlaceholderData ? "opacity-60" : undefined}>
            <DataList
              caption="Incidents"
              rows={q.data.items}
              href={(i) => `/app/incidents/${i.id}`}
              columns={[
                { key: "ref", header: "Ref", className: "w-[100px]", cell: (i) => <Link to={`/app/incidents/${i.id}`} className="ref-id font-semibold text-ink hover:underline">{i.reference}</Link> },
                { key: "title", header: "What happened", cell: (i) => <span className="line-clamp-1">{i.title}</span> },
                { key: "kind", header: "Type", className: "w-[140px]", cell: (i) => <Badge tone={i.kind === "near_miss" ? "neutral" : "dark"}>{label(INCIDENT_KINDS, i.kind)}</Badge> },
                { key: "site", header: "Site", wide: true, className: "w-[190px]", cell: (i) => <span className="line-clamp-1 text-muted">{i.site.name}</span> },
                { key: "risk", header: "Potential", className: "w-[130px]", cell: (i) => <RiskChip size="sm" band={i.risk?.band} score={i.risk?.score} /> },
                { key: "status", header: "Status", className: "w-[130px]", cell: (i) => <StatusBadge status={i.status} /> },
                { key: "date", header: "Occurred", className: "w-[110px]", cell: (i) => <span className="text-muted">{formatDate(i.occurred_at)}</span> },
                { key: "reported", header: "Reported", wide: true, className: "w-[110px]", cell: (i) => <span className="text-muted">{formatDate(i.reported_at)}</span> },
              ]}
              card={(i) => (
                <Link to={`/app/incidents/${i.id}`} className="block px-4 py-3 active:bg-hover">
                  <div className="flex items-center justify-between gap-2">
                    <RefId>{i.reference}</RefId>
                    <StatusBadge status={i.status} />
                  </div>
                  <p className="mt-1 text-[14px] font-medium text-ink">{i.title}</p>
                  <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-muted">
                    <Badge tone={i.kind === "near_miss" ? "neutral" : "dark"}>{label(INCIDENT_KINDS, i.kind)}</Badge>
                    <span>{i.site.name}</span>
                    <span>· occurred {formatDate(i.occurred_at)}</span>
                    <span>· reported {formatDate(i.reported_at)}</span>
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
