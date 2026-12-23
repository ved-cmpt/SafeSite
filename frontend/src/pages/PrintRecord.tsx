import { useQuery } from "@tanstack/react-query";
import { ChevronLeft, Printer } from "lucide-react";
import type { ReactNode } from "react";
import { Link, useParams } from "react-router";

import { Logo } from "@/components/Logo";
import { RiskChip } from "@/components/Risk";
import { Button, ErrorState, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { formatDate, formatDateTime } from "@/lib/format";
import { AUDIT_ACTIONS, HAZARD_CATEGORIES, INCIDENT_KINDS, STATUS_LABELS, label } from "@/lib/labels";
import type { Action, AuditEvent, Hazard, Incident, Inspection, Page } from "@/lib/types";

type Kind = "hazard" | "incident" | "inspection";
const ENDPOINT: Record<Kind, string> = { hazard: "/hazards/", incident: "/incidents/", inspection: "/inspections/" };

function Row({ k, v }: { k: string; v: ReactNode }) {
  return (
    <tr className="border-b border-line align-top">
      <th scope="row" className="w-44 py-1.5 pr-4 text-left font-medium text-muted">
        {k}
      </th>
      <td className="py-1.5 whitespace-pre-line text-ink">{v || "—"}</td>
    </tr>
  );
}

/** A plain, printable summary of one record with its actions and history. */
export default function PrintRecord() {
  const { type = "hazard", id = "" } = useParams();
  const kind = (["hazard", "incident", "inspection"].includes(type) ? type : "hazard") as Kind;
  const record = useQuery({ queryKey: ["print", kind, id], queryFn: () => api<Hazard & Incident & Inspection>(ENDPOINT[kind] + id) });
  const actions = useQuery({
    queryKey: ["print-actions", kind, id],
    queryFn: () => api<Page<Action>>("/actions", { query: { [`${kind}_id`]: id, page_size: 100 } }),
  });
  const audit = useQuery({ queryKey: ["audit", kind, id], queryFn: () => api<AuditEvent[]>(`/audit/${kind}/${id}`) });

  if (record.isPending) return <Spinner />;
  if (record.isError) return <ErrorState error={record.error} />;
  const r = record.data;
  const back = `/app/${kind === "inspection" ? "inspections" : `${kind}s`}/${id}`;

  return (
    <div className="mx-auto max-w-3xl bg-white p-6 text-[13px] print:p-0">
      <div className="no-print mb-6 flex items-center justify-between">
        <Link to={back} className="inline-flex items-center gap-1 text-muted hover:text-ink">
          <ChevronLeft className="size-4" aria-hidden /> Back to record
        </Link>
        <Button variant="dark" onClick={() => window.print()}>
          <Printer className="size-4" aria-hidden /> Print
        </Button>
      </div>
      <header className="flex items-start justify-between border-b-2 border-navy-900 pb-3">
        <div>
          <Logo />
          <p className="mt-1 text-xs text-muted">Synthetic demo data · not a compliance record</p>
        </div>
        <div className="text-right">
          <p className="ref-id text-base font-semibold text-ink">{r.reference}</p>
          <p className="text-xs text-muted">Printed {formatDateTime(new Date().toISOString())}</p>
        </div>
      </header>
      <main id="main">
        <h1 className="mt-4 text-lg font-semibold text-ink">{kind === "inspection" ? `${r.template.name} · ${r.area}` : r.title}</h1>
        <table className="mt-3 w-full">
          <tbody>
            <Row k="Status" v={label(STATUS_LABELS, r.status)} />
            <Row k="Site" v={r.site.name} />
            {kind === "hazard" ? (
              <>
                <Row k="Category" v={label(HAZARD_CATEGORIES, r.category)} />
                <Row k="Observed" v={formatDateTime(r.observed_at)} />
                <Row k="Reported by" v={r.reporter.name} />
                <Row k="Location" v={r.location} />
                <Row k="Description" v={r.description} />
                <Row k="Immediate controls" v={r.immediate_controls} />
                <Row k="Current risk" v={r.risk ? <RiskChip band={r.risk.band} score={r.risk.score} /> : "Unassessed"} />
              </>
            ) : null}
            {kind === "incident" ? (
              <>
                <Row k="Type" v={label(INCIDENT_KINDS, r.kind)} />
                <Row k="Occurred" v={formatDateTime(r.occurred_at)} />
                <Row k="Reported by" v={r.reporter.name} />
                <Row k="What happened" v={r.summary} />
                <Row k="Contributing factors" v={r.contributing_factors} />
                <Row k="Investigation" v={r.investigation_summary} />
                <Row k="No-action rationale" v={r.no_action_rationale} />
              </>
            ) : null}
            {kind === "inspection" ? (
              <>
                <Row k="Inspector" v={r.inspector.name} />
                <Row k="Scheduled" v={formatDate(r.scheduled_for)} />
                <Row k="Template" v={`${r.template.name} v${r.template_version}`} />
                <Row k="Result" v={`${r.summary.passed} pass · ${r.summary.failed} fail · ${r.summary.not_applicable} N/A${r.summary.pass_percentage === null ? "" : ` · ${r.summary.pass_percentage}% pass`}`} />
              </>
            ) : null}
          </tbody>
        </table>

        {kind === "inspection" ? (
          <>
            <h2 className="mt-6 mb-2 text-sm font-semibold">Checklist</h2>
            <table className="w-full">
              <tbody>
                {r.answers.map((a) => (
                  <tr key={a.item.id} className="border-b border-line align-top">
                    <td className="w-8 py-1 font-mono text-muted">{a.item.position}</td>
                    <td className="py-1 text-ink">
                      {a.item.question}
                      {a.notes ? <span className="block text-muted">“{a.notes}”</span> : null}
                    </td>
                    <td className="w-16 py-1 text-right font-semibold">{a.result === "na" ? "N/A" : (a.result ?? "—").toUpperCase()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        ) : null}

        <h2 className="mt-6 mb-2 text-sm font-semibold">Corrective actions</h2>
        {actions.data?.items.length ? (
          <table className="w-full">
            <thead>
              <tr className="border-b border-line text-left text-xs text-muted">
                <th className="py-1 font-medium">Ref</th>
                <th className="py-1 font-medium">Action</th>
                <th className="py-1 font-medium">Owner</th>
                <th className="py-1 font-medium">Due</th>
                <th className="py-1 font-medium">Status</th>
              </tr>
            </thead>
            <tbody>
              {actions.data.items.map((a) => (
                <tr key={a.id} className="border-b border-line">
                  <td className="ref-id py-1">{a.reference}</td>
                  <td className="py-1">{a.title}</td>
                  <td className="py-1">{a.owner.name}</td>
                  <td className="py-1">{formatDate(a.due_date)}</td>
                  <td className="py-1">{label(STATUS_LABELS, a.status)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p className="text-muted">None.</p>
        )}

        <h2 className="mt-6 mb-2 text-sm font-semibold">History</h2>
        <table className="w-full">
          <tbody>
            {audit.data?.map((e) => (
              <tr key={e.id} className="border-b border-line align-top">
                <td className="w-36 py-1 text-muted">{formatDateTime(e.created_at)}</td>
                <td className="py-1">
                  {label(AUDIT_ACTIONS, e.action)} · {e.actor}
                  {e.reason ? <span className="block text-muted">“{e.reason}”</span> : null}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </main>
    </div>
  );
}
