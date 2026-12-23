import { useQuery } from "@tanstack/react-query";
import clsx from "clsx";
import { CheckCircle2, CircleDot, Undo2 } from "lucide-react";
import { Link } from "react-router";

import { Badge, Card, CardHeader, ErrorState, Skeleton, StatusBadge } from "@/components/ui";
import { api } from "@/lib/api";
import { formatDate, formatDateTime } from "@/lib/format";
import type { Trail, TrailEvent } from "@/lib/types";

const STATE_LABEL = { open: "Open", disposed: "Dispositioned", verified: "Verified" } as const;
const STATE_TONE = { open: "warn", disposed: "neutral", verified: "ok" } as const;

function EventIcon({ kind }: { kind: string }) {
  if (kind === "reject") return <Undo2 className="size-3.5 text-warn" aria-hidden />;
  if (kind === "verify") return <CheckCircle2 className="size-3.5 text-ok" aria-hidden />;
  return <CircleDot className="size-3.5 text-subtle" aria-hidden />;
}

function Event({ e }: { e: TrailEvent }) {
  return (
    <li className="relative flex gap-2 pb-2 last:pb-0">
      <span className="mt-0.5 shrink-0">
        <EventIcon kind={e.kind} />
      </span>
      <div className="min-w-0 text-[13px]">
        <p className={clsx("text-ink", e.kind === "reject" && "font-medium")}>
          {e.label}
          {e.actor ? <span className="text-muted"> · {e.actor.name}</span> : null}
        </p>
        <p className="text-xs text-muted">{formatDateTime(e.at)}</p>
        {e.reason ? <p className="mt-0.5 text-xs text-ink">Reason: {e.reason}</p> : null}
        {e.completion_note ? <p className="mt-0.5 text-xs text-ink">Note: {e.completion_note}</p> : null}
        {e.evidence_reference ? <p className="mt-0.5 text-xs text-ink">Evidence: {e.evidence_reference}</p> : null}
      </div>
    </li>
  );
}

/** One timeline from each failed item to the action that fixed it and who verified it. */
export function FindingTrail({ inspectionId }: { inspectionId: string }) {
  const q = useQuery({ queryKey: ["inspections", inspectionId, "trail"], queryFn: () => api<Trail>(`/inspections/${inspectionId}/trail`) });
  return (
    <Card aria-labelledby="trail-title" data-testid="finding-trail">
      <CardHeader id="trail-title" title="Finding trail" />
      {q.isPending ? <Skeleton rows={3} /> : null}
      {q.isError ? <ErrorState error={q.error} onRetry={() => void q.refetch()} /> : null}
      {q.data && q.data.items.length === 0 ? <p className="px-4 pb-4 text-[13px] text-muted">No failed items, so nothing to follow up.</p> : null}
      {q.data && q.data.items.length > 0 ? (
        <ol className="divide-y divide-line">
          {q.data.items.map((item) => (
            <li key={item.answer_id} className="px-4 py-3">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono text-xs text-muted">Item {item.position}</span>
                <Badge tone={STATE_TONE[item.state]}>{STATE_LABEL[item.state]}</Badge>
              </div>
              <p className="mt-1 text-[13px] font-medium text-ink">{item.question}</p>
              <p className="text-xs text-muted">
                Failed · {item.answered_by.name} · {formatDateTime(item.answered_at)}
                {item.observation ? ` · “${item.observation}”` : ""}
              </p>
              {item.disposition_note ? (
                <p className="mt-1 text-xs text-ink">
                  Disposition{item.disposition_by ? ` by ${item.disposition_by.name}` : ""}: {item.disposition_note}
                </p>
              ) : null}
              {item.linked_hazard_id ? (
                <Link to={`/app/hazards/${item.linked_hazard_id}`} className="mt-1 inline-block text-xs text-link hover:underline">
                  Linked hazard
                </Link>
              ) : null}
              {item.actions.map((a) => (
                <div key={a.id} className="mt-2 rounded-md border border-line p-2.5">
                  <div className="flex flex-wrap items-center gap-2">
                    {a.can_open ? (
                      <Link to={`/app/actions/${a.id}`} className="ref-id text-[13px] font-semibold text-ink hover:underline">
                        {a.reference}
                      </Link>
                    ) : (
                      <span className="ref-id text-[13px] font-semibold text-ink">{a.reference}</span>
                    )}
                    <StatusBadge status={a.status} kind="action" />
                    {a.returned_count ? <Badge tone="warn">Returned {a.returned_count}×</Badge> : null}
                  </div>
                  <p className="mt-1 text-[13px] text-ink">{a.title}</p>
                  <p className="text-xs text-muted">
                    Owner {a.owner.name} · due {formatDate(a.due_date)}
                    {a.is_overdue ? <span className="font-medium text-danger"> · overdue</span> : null}
                  </p>
                  {a.events.length ? (
                    <ol className="mt-2 border-l border-line pl-2.5" aria-label={`History of ${a.reference}`}>
                      {a.events.map((e, i) => (
                        <Event key={`${e.at}-${i}`} e={e} />
                      ))}
                    </ol>
                  ) : null}
                </div>
              ))}
            </li>
          ))}
        </ol>
      ) : null}
    </Card>
  );
}
