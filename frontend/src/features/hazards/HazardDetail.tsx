import { useQuery } from "@tanstack/react-query";
import { Pencil } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useParams } from "react-router";

import { Modal } from "@/components/Dialog";
import { RiskChip } from "@/components/Risk";
import { Button, Card, CardHeader, Field, InlineError, Input, KeyValue, Prose, Select, StatusBadge, Textarea } from "@/components/ui";
import { AuditTimeline, EvidenceList } from "@/features/shared/History";
import { LinkedActions } from "@/features/shared/LinkedActions";
import { Notice, RecordHeader, RecordState } from "@/features/shared/RecordLayout";
import { RiskPanel } from "@/features/shared/RiskPanel";
import { TransitionBar } from "@/features/shared/Transitions";
import { api, isApiError } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { HAZARD_CATEGORIES, label } from "@/lib/labels";
import { useWrite } from "@/lib/mutations";
import type { Hazard } from "@/lib/types";

type EditValues = Pick<Hazard, "title" | "category" | "location" | "description" | "immediate_controls" | "suggested_follow_up">;

function EditHazard({ h, onDone }: { h: Hazard; onDone: () => void }) {
  const form = useForm<EditValues>({
    defaultValues: { title: h.title, category: h.category, location: h.location, description: h.description, immediate_controls: h.immediate_controls, suggested_follow_up: h.suggested_follow_up },
  });
  const write = useWrite<EditValues & { expected_version: number }>({ method: "PATCH", path: `/hazards/${h.id}`, success: "Changes saved", onSuccess: onDone });
  const fe = (k: string) => (write.error && isApiError(write.error) ? write.error.fieldErrors[k] : undefined);
  return (
    <form noValidate onSubmit={form.handleSubmit((v) => write.mutate({ ...v, expected_version: h.version }))} className="space-y-4">
      <Field id="e-title" label="Title" required error={fe("title")}>
        <Input id="e-title" {...form.register("title")} />
      </Field>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Field id="e-cat" label="Category" required>
          <Select id="e-cat" {...form.register("category")}>
            {Object.entries(HAZARD_CATEGORIES).map(([v, t]) => (
              <option key={v} value={v}>
                {t}
              </option>
            ))}
          </Select>
        </Field>
        <Field id="e-loc" label="Location">
          <Input id="e-loc" {...form.register("location")} />
        </Field>
      </div>
      <Field id="e-desc" label="Description" required error={fe("description")}>
        <Textarea id="e-desc" rows={3} {...form.register("description")} />
      </Field>
      <Field id="e-ctl" label="Immediate controls">
        <Textarea id="e-ctl" rows={2} {...form.register("immediate_controls")} />
      </Field>
      <Field id="e-fu" label="Suggested fix">
        <Textarea id="e-fu" rows={2} {...form.register("suggested_follow_up")} />
      </Field>
      <InlineError message={write.error && isApiError(write.error) && !Object.keys(write.error.fieldErrors).length ? write.error.message : null} />
      <div className="flex justify-end gap-2">
        <Button onClick={onDone}>Cancel</Button>
        <Button type="submit" variant="primary" loading={write.isPending}>
          Save changes
        </Button>
      </div>
    </form>
  );
}

export default function HazardDetail() {
  const { id = "" } = useParams();
  const q = useQuery({ queryKey: ["hazard", id], queryFn: () => api<Hazard>(`/hazards/${id}`) });
  const [editing, setEditing] = useState(false);

  return (
    <RecordState query={q}>
      {() => {
        const h = q.data!;
        const pendingReview = h.risk && h.risk.review_status === "proposed" && (h.risk.band === "high" || h.risk.band === "critical");
        return (
          <>
            <RecordHeader
              busy={q.isFetching}
              back={{ to: "/app/hazards", label: "Hazards" }}
              reference={h.reference}
              title={h.title}
              badges={
                <>
                  <StatusBadge status={h.status} />
                  <RiskChip band={h.risk?.band} score={h.risk?.score} pending={Boolean(pendingReview)} />
                </>
              }
              meta={
                <>
                  {h.site.name} · {label(HAZARD_CATEGORIES, h.category)} · reported by {h.reporter.name}
                </>
              }
              printPath={h.status !== "draft" ? `/print/hazard/${h.id}` : undefined}
              actions={
                <>
                  {h.can_edit ? (
                    <Button onClick={() => setEditing(true)}>
                      <Pencil className="size-4" aria-hidden /> Edit
                    </Button>
                  ) : null}
                  <TransitionBar
                    path={`/hazards/${h.id}/transitions`}
                    version={h.version}
                    allowed={h.allowed_transitions}
                    primary={["submit", "start_review", "require_action", "request_closure", "close"]}
                    specs={{
                      submit: { success: `${h.reference} submitted` },
                      start_review: { success: "Review started" },
                      require_action: { success: "Marked as action required. Add corrective actions below." },
                      monitor: { reason: { label: "Why monitoring is enough" }, success: "Hazard set to monitored" },
                      request_closure: { success: "Ready for HSE closure" },
                      close: { confirm: "Closing locks the record. Required actions must already be verified or cancelled.", reason: { label: "Closure note", required: false }, success: `${h.reference} closed` },
                      void: { reason: { label: "Why is this report void (e.g. duplicate)?" }, tone: "danger", success: "Report voided" },
                      reopen: { reason: { label: "Why reopen?" }, success: "Hazard reopened" },
                    }}
                  />
                </>
              }
            />
            {pendingReview ? <Notice>This {h.risk!.band} rating needs HSE review before corrective action can be required.</Notice> : null}
            {h.status === "draft" ? <Notice tone="info">Draft. Only you can see it until you submit.</Notice> : null}
            {h.status === "closed" && h.closure_reason ? <Notice tone="info">Closed: {h.closure_reason}</Notice> : null}
            {(h.status === "voided" || h.status === "monitored") && h.status_reason ? <Notice tone="info">{h.status === "voided" ? "Voided" : "Monitoring"}: {h.status_reason}</Notice> : null}

            <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_380px]">
              <div className="space-y-4">
                <Card aria-labelledby="details-title">
                  <CardHeader id="details-title" title="Report" />
                  <div className="space-y-4 p-4">
                    <Prose>{h.description}</Prose>
                    <KeyValue
                      items={[
                        ["Observed", formatDateTime(h.observed_at)],
                        ["Location", h.location],
                        ["Immediate controls", h.immediate_controls],
                        ["Suggested fix", h.suggested_follow_up],
                        ["Submitted", formatDateTime(h.submitted_at)],
                        ["Reviewed by", h.reviewed_by?.name],
                      ]}
                    />
                  </div>
                </Card>
                {h.status !== "draft" ? (
                  <LinkedActions filter={{ hazard_id: h.id, status: "" }} source={{ hazard_id: h.id }} siteId={h.site.id} canAdd={h.can_add_action} />
                ) : null}
                <EvidenceList parentId={h.id} />
              </div>
              <div className="space-y-4">
                {h.status !== "draft" ? <RiskPanel base={`/hazards/${h.id}`} canAssess={h.can_assess} /> : null}
                <AuditTimeline type="hazard" id={h.id} />
              </div>
            </div>
            <Modal open={editing} onOpenChange={setEditing} title={`Edit ${h.reference}`} wide>
              {editing ? <EditHazard h={h} onDone={() => setEditing(false)} /> : null}
            </Modal>
          </>
        );
      }}
    </RecordState>
  );
}
