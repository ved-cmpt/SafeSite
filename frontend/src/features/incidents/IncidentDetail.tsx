import { useQuery } from "@tanstack/react-query";
import { Lock, Pencil } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useParams } from "react-router";

import { Modal } from "@/components/Dialog";
import { RiskChip } from "@/components/Risk";
import { Badge, Button, Card, CardHeader, Field, InlineError, KeyValue, Prose, StatusBadge, Textarea } from "@/components/ui";
import { AuditTimeline, EvidenceList } from "@/features/shared/History";
import { LinkedActions } from "@/features/shared/LinkedActions";
import { Notice, RecordHeader, RecordState } from "@/features/shared/RecordLayout";
import { RiskPanel } from "@/features/shared/RiskPanel";
import { TransitionBar } from "@/features/shared/Transitions";
import { api, isApiError } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { INCIDENT_KINDS, label } from "@/lib/labels";
import { useWrite } from "@/lib/mutations";
import type { Incident } from "@/lib/types";

type InvestigationValues = { contributing_factors: string; investigation_summary: string };

function EditInvestigation({ i, onDone }: { i: Incident; onDone: () => void }) {
  const form = useForm<InvestigationValues>({ defaultValues: { contributing_factors: i.contributing_factors, investigation_summary: i.investigation_summary } });
  const write = useWrite<InvestigationValues & { expected_version: number }>({ method: "PATCH", path: `/incidents/${i.id}`, success: "Investigation saved", onSuccess: onDone });
  const fe = (k: string) => (write.error && isApiError(write.error) ? write.error.fieldErrors[k] : undefined);
  return (
    <form noValidate onSubmit={form.handleSubmit((v) => write.mutate({ ...v, expected_version: i.version }))} className="space-y-4">
      <Field id="cf" label="Contributing factors" error={fe("contributing_factors")}>
        <Textarea id="cf" rows={3} {...form.register("contributing_factors")} />
      </Field>
      <Field id="is" label="Investigation summary" hint="At least 20 characters before actions can be required." error={fe("investigation_summary")}>
        <Textarea id="is" rows={5} {...form.register("investigation_summary")} />
      </Field>
      <InlineError message={write.error && isApiError(write.error) && !Object.keys(write.error.fieldErrors).length ? write.error.message : null} />
      <div className="flex justify-end gap-2">
        <Button onClick={onDone}>Cancel</Button>
        <Button type="submit" variant="primary" loading={write.isPending}>
          Save
        </Button>
      </div>
    </form>
  );
}

export default function IncidentDetail() {
  const { id = "" } = useParams();
  const q = useQuery({ queryKey: ["incident", id], queryFn: () => api<Incident>(`/incidents/${id}`) });
  const [editing, setEditing] = useState(false);

  return (
    <RecordState query={q}>
      {() => {
        const i = q.data!;
        return (
          <>
            <RecordHeader
              busy={q.isFetching}
              back={{ to: "/app/incidents", label: "Incidents" }}
              reference={i.reference}
              title={i.title}
              badges={
                <>
                  <Badge tone={i.kind === "near_miss" ? "neutral" : "dark"}>{label(INCIDENT_KINDS, i.kind)}</Badge>
                  <StatusBadge status={i.status} />
                  <RiskChip band={i.risk?.band} score={i.risk?.score} />
                </>
              }
              meta={
                <>
                  {i.site.name} · reported by {i.reporter.name} · {formatDateTime(i.occurred_at)}
                </>
              }
              printPath={i.status !== "draft" ? `/print/incident/${i.id}` : undefined}
              actions={
                <TransitionBar
                  path={`/incidents/${i.id}/transitions`}
                  version={i.version}
                  allowed={i.allowed_transitions}
                  primary={["submit", "start_review", "start_investigation", "require_action", "request_verification", "close"]}
                  specs={{
                    start_review: { success: "Review started" },
                    start_investigation: { success: "Investigation started" },
                    require_action: { success: "Marked as action required. Add corrective actions below." },
                    mark_no_action_required: { reason: { label: "Why no corrective action is needed", min: 20 }, success: "Sent to verification without actions" },
                    close: { confirm: "Closing requires every required action to be verified or cancelled.", reason: { label: "Closure note", required: false }, success: `${i.reference} closed` },
                    void: { reason: { label: "Why void this report?" }, tone: "danger" },
                    reopen: { reason: { label: "Why reopen?" }, success: "Incident reopened for investigation" },
                    request_verification: { success: "Sent to HSE for verification" },
                  }}
                />
              }
            />
            {i.no_action_rationale ? <Notice tone="info">No corrective action required: {i.no_action_rationale}</Notice> : null}
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_380px]">
              <div className="space-y-4">
                <Card aria-labelledby="report-title">
                  <CardHeader id="report-title" title={<span className="inline-flex items-center gap-2">Original report {i.status !== "draft" ? <Lock className="size-3.5 text-muted" aria-label="Locked after submission" /> : null}</span>} />
                  <div className="space-y-4 p-4">
                    <Prose>{i.summary}</Prose>
                    <KeyValue
                      items={[
                        ["Location", i.location],
                        ["Immediate response", i.immediate_response],
                        ["Could have been", i.potential_consequence],
                        ["Reported", formatDateTime(i.reported_at)],
                      ]}
                    />
                  </div>
                </Card>
                <Card aria-labelledby="inv-title">
                  <CardHeader
                    id="inv-title"
                    title="Investigation"
                    actions={
                      i.can_edit_investigation ? (
                        <Button size="sm" onClick={() => setEditing(true)}>
                          <Pencil className="size-3.5" aria-hidden /> Edit
                        </Button>
                      ) : null
                    }
                  />
                  <div className="space-y-3 p-4">
                    <div>
                      <p className="mb-1 text-xs font-medium text-muted">Contributing factors</p>
                      <Prose>{i.contributing_factors}</Prose>
                    </div>
                    <div>
                      <p className="mb-1 text-xs font-medium text-muted">Summary</p>
                      <Prose>{i.investigation_summary}</Prose>
                    </div>
                  </div>
                </Card>
                {i.status !== "draft" ? <LinkedActions filter={{ incident_id: i.id }} source={{ incident_id: i.id }} siteId={i.site.id} canAdd={i.can_add_action} /> : null}
                <EvidenceList parentId={i.id} />
              </div>
              <div className="space-y-4">
                {i.status !== "draft" ? <RiskPanel base={`/incidents/${i.id}`} canAssess={i.can_assess} /> : null}
                <AuditTimeline type="incident" id={i.id} />
              </div>
            </div>
            <Modal open={editing} onOpenChange={setEditing} title={`Investigation · ${i.reference}`} wide>
              {editing ? <EditInvestigation i={i} onDone={() => setEditing(false)} /> : null}
            </Modal>
          </>
        );
      }}
    </RecordState>
  );
}
