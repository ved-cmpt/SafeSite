import { useQuery, useQueryClient } from "@tanstack/react-query";
import clsx from "clsx";
import { AlertTriangle, Check, Minus, Plus, X } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router";

import { useToast } from "@/app/toast";
import { Modal } from "@/components/Dialog";
import { Badge, Button, Card, CardHeader, Field, InlineError, KeyValue, StatusBadge, Textarea } from "@/components/ui";
import { FindingTrail } from "@/features/inspections/FindingTrail";
import { AuditTimeline } from "@/features/shared/History";
import { NewActionForm } from "@/features/shared/LinkedActions";
import { Notice, RecordHeader, RecordState } from "@/features/shared/RecordLayout";
import { TransitionBar } from "@/features/shared/Transitions";
import { api, isApiError } from "@/lib/api";
import { formatDate, formatDateTime } from "@/lib/format";
import { conflictMessage } from "@/lib/mutations";
import type { Answer, Hazard, Inspection } from "@/lib/types";

const RESULTS = [
  { value: "pass", text: "Pass", icon: Check, on: "bg-ok text-white border-ok" },
  { value: "fail", text: "Fail", icon: X, on: "bg-danger text-white border-danger" },
  { value: "na", text: "N/A", icon: Minus, on: "bg-navy-700 text-white border-navy-700" },
] as const;

function AnswerRow({ ins, answer, onAction, onHazard, onDispose }: { ins: Inspection; answer: Answer; onAction: (a: Answer) => void; onHazard: (a: Answer) => void; onDispose: (a: Answer) => void }) {
  const qc = useQueryClient();
  const toast = useToast();
  const [draft, setDraft] = useState<"fail" | "na" | null>(null);
  const [notes, setNotes] = useState(answer.notes);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const shown = draft ?? answer.result;
  const groupId = `item-${answer.item.id}`;

  async function save(result: "pass" | "fail" | "na", text: string) {
    setBusy(true);
    setError(null);
    try {
      await api(`/inspections/${ins.id}/answers/${answer.item.id}`, { method: "PUT", body: { result, notes: text } });
      await qc.invalidateQueries({ queryKey: ["inspection", ins.id] });
      setDraft(null);
    } catch (err) {
      const msg = isApiError(err) ? (err.fieldErrors.notes ?? err.message) : "Couldn't save";
      setError(msg);
      if (isApiError(err) && err.code === "finding_has_links") toast.error(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <li className={clsx("px-4 py-3", answer.result === "fail" && "bg-danger-bg/40")}>
      <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between sm:gap-4">
        <div className="min-w-0">
          <p id={groupId} className="text-[14px] text-ink">
            <span className="mr-2 font-mono text-xs text-muted">{answer.item.position}.</span>
            {answer.item.question}
          </p>
          <p className="mt-0.5 text-xs text-muted">
            {answer.item.category}
            {answer.item.required ? "" : " · optional"}
          </p>
        </div>
        {ins.can_answer ? (
          <div role="group" aria-labelledby={groupId} className="flex shrink-0 gap-1">
            {RESULTS.map((r) => (
              <button
                key={r.value}
                type="button"
                disabled={busy}
                aria-pressed={shown === r.value}
                onClick={() => {
                  if (r.value === "pass") void save("pass", "");
                  else {
                    setDraft(r.value);
                    setNotes(answer.result === r.value ? answer.notes : "");
                  }
                }}
                className={clsx(
                  "inline-flex h-9 min-w-[64px] items-center justify-center gap-1 rounded-md border px-2.5 text-[13px] font-medium",
                  shown === r.value ? r.on : "border-line-strong bg-surface text-ink hover:bg-hover",
                )}
              >
                <r.icon className="size-3.5" aria-hidden /> {r.text}
              </button>
            ))}
          </div>
        ) : answer.result ? (
          <Badge tone={answer.result === "pass" ? "ok" : answer.result === "fail" ? "danger" : "neutral"}>{answer.result === "na" ? "N/A" : answer.result === "pass" ? "Pass" : "Fail"}</Badge>
        ) : (
          <Badge>Not answered</Badge>
        )}
      </div>

      {draft ? (
        <div className="mt-3 space-y-2">
          <Field id={`notes-${answer.item.id}`} label={draft === "fail" ? "What's wrong" : "Why not applicable"} required error={error ?? undefined}>
            <Textarea id={`notes-${answer.item.id}`} rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} autoFocus />
          </Field>
          <div className="flex gap-2">
            <Button size="sm" variant="dark" loading={busy} onClick={() => void save(draft, notes)}>
              Save {draft === "fail" ? "failure" : "N/A"}
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setDraft(null)}>
              Cancel
            </Button>
          </div>
        </div>
      ) : (
        <>
          {answer.notes ? <p className="mt-1.5 text-[13px] text-ink">“{answer.notes}”</p> : null}
          {error ? <InlineError message={error} /> : null}
        </>
      )}

      {answer.result === "fail" && !draft ? (
        <div className="mt-2.5 space-y-1.5 border-l-2 border-danger pl-3">
          {answer.actions.map((a) => (
            <p key={a.id} className="text-[13px]">
              <Link to={`/app/actions/${a.id}`} className="text-link hover:underline">
                <span className="ref-id">{a.reference}</span> {a.title}
              </Link>{" "}
              <StatusBadge status={a.status} kind="action" />
            </p>
          ))}
          {answer.linked_hazard ? (
            <p className="text-[13px]">
              Hazard:{" "}
              <Link to={`/app/hazards/${answer.linked_hazard.id}`} className="text-link hover:underline">
                {answer.linked_hazard.name}
              </Link>
            </p>
          ) : null}
          {answer.disposition_note ? (
            <p className="text-[13px] text-ink">
              HSE disposition: “{answer.disposition_note}” <span className="text-xs text-muted">· {answer.disposition_by?.name}</span>
            </p>
          ) : null}
          {!answer.disposed ? <p className="text-xs font-medium text-danger">Needs an action, a linked hazard or an HSE disposition before review.</p> : null}
          <div className="flex flex-wrap gap-2 pt-1">
            {ins.can_add_action ? (
              <Button size="sm" onClick={() => onAction(answer)}>
                <Plus className="size-3.5" aria-hidden /> Action
              </Button>
            ) : null}
            {ins.can_add_action && !answer.linked_hazard ? (
              <Button size="sm" onClick={() => onHazard(answer)}>
                <AlertTriangle className="size-3.5" aria-hidden /> Raise hazard
              </Button>
            ) : null}
            {ins.can_dispose && !answer.disposition_note ? (
              <Button size="sm" onClick={() => onDispose(answer)}>
                Disposition
              </Button>
            ) : null}
          </div>
        </div>
      ) : null}
    </li>
  );
}

function TextDialog({ open, onClose, title, description, fieldLabel, min, submitLabel, onSubmit }: { open: boolean; onClose: () => void; title: string; description?: string; fieldLabel: string; min: number; submitLabel: string; onSubmit: (text: string) => Promise<void> }) {
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  return (
    <Modal
      open={open}
      onOpenChange={(o) => {
        if (!o) {
          setText("");
          setError(null);
          onClose();
        }
      }}
      title={title}
      description={description}
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button
            variant="primary"
            loading={busy}
            onClick={async () => {
              if (text.trim().length < min) {
                setError(`At least ${min} characters`);
                return;
              }
              setBusy(true);
              try {
                await onSubmit(text.trim());
                setText("");
                onClose();
              } catch (err) {
                setError(conflictMessage(err));
              } finally {
                setBusy(false);
              }
            }}
          >
            {submitLabel}
          </Button>
        </>
      }
    >
      <Field id="text-dialog" label={fieldLabel} required error={error ?? undefined}>
        <Textarea id="text-dialog" rows={3} value={text} onChange={(e) => setText(e.target.value)} />
      </Field>
    </Modal>
  );
}

export default function InspectionDetail() {
  const { id = "" } = useParams();
  const q = useQuery({ queryKey: ["inspection", id], queryFn: () => api<Inspection>(`/inspections/${id}`) });
  const qc = useQueryClient();
  const toast = useToast();
  const [actionFor, setActionFor] = useState<Answer | null>(null);
  const [hazardFor, setHazardFor] = useState<Answer | null>(null);
  const [disposeFor, setDisposeFor] = useState<Answer | null>(null);

  return (
    <RecordState query={q}>
      {() => {
        const ins = q.data!;
        const s = ins.summary;
        const categories = [...new Set(ins.answers.map((a) => a.item.category))];
        return (
          <>
            <RecordHeader
              busy={q.isFetching}
              back={{ to: "/app/inspections", label: "Inspections" }}
              reference={ins.reference}
              title={`${ins.template.name} · ${ins.area}`}
              badges={<StatusBadge status={ins.status} />}
              meta={
                <>
                  {ins.site.name} · {ins.inspector.name} · {formatDate(ins.scheduled_for)} · template v{ins.template_version}
                </>
              }
              printPath={`/print/inspection/${ins.id}`}
              actions={
                <TransitionBar
                  path={`/inspections/${ins.id}/transitions`}
                  version={ins.version}
                  allowed={ins.allowed_transitions}
                  primary={["start", "submit", "review", "close"]}
                  specs={{
                    start: { success: "Inspection started" },
                    submit: { confirm: "Answers are locked after submission.", success: `${ins.reference} submitted` },
                    review: { success: "Inspection reviewed" },
                    close: { success: `${ins.reference} closed` },
                  }}
                />
              }
            />
            {ins.status === "in_progress" && s.required_unanswered > 0 ? <Notice tone="info">{s.required_unanswered} required items still need an answer before you can submit.</Notice> : null}
            {ins.status === "submitted" && s.open_findings > 0 ? <Notice>{s.open_findings} failed items need an action, a linked hazard or an HSE disposition before review.</Notice> : null}

            <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_340px]">
              <div className="space-y-4">
                {categories.map((cat) => (
                  <Card key={cat} aria-labelledby={`cat-${cat}`}>
                    <CardHeader id={`cat-${cat}`} title={cat} />
                    <ul className="divide-y divide-line">
                      {ins.answers
                        .filter((a) => a.item.category === cat)
                        .map((a) => (
                          <AnswerRow key={a.item.id} ins={ins} answer={a} onAction={setActionFor} onHazard={setHazardFor} onDispose={setDisposeFor} />
                        ))}
                    </ul>
                  </Card>
                ))}
              </div>
              <div className="space-y-4">
                <Card aria-labelledby="sum-title">
                  <CardHeader id="sum-title" title="Summary" />
                  <div className="grid grid-cols-3 divide-x divide-line border-b border-line text-center">
                    <div className="p-3">
                      <p className="font-mono text-xl font-semibold text-ok">{s.passed}</p>
                      <p className="text-xs text-muted">Pass</p>
                    </div>
                    <div className="p-3">
                      <p className="font-mono text-xl font-semibold text-danger">{s.failed}</p>
                      <p className="text-xs text-muted">Fail</p>
                    </div>
                    <div className="p-3">
                      <p className="font-mono text-xl font-semibold text-ink">{s.not_applicable}</p>
                      <p className="text-xs text-muted">N/A</p>
                    </div>
                  </div>
                  <div className="p-4">
                    <KeyValue
                      items={[
                        ["Pass rate", s.pass_percentage === null ? "Unavailable (no pass or fail answers)" : `${s.pass_percentage}% (N/A excluded)`],
                        ["Answered", `${s.answered} of ${s.total_items}`],
                        ["Submitted", formatDateTime(ins.submitted_at)],
                        ["Reviewed", ins.reviewed_by ? `${ins.reviewed_by.name} · ${formatDateTime(ins.reviewed_at)}` : ""],
                      ]}
                    />
                  </div>
                </Card>
                {ins.status !== "in_progress" && s.failed > 0 ? <FindingTrail inspectionId={ins.id} /> : null}
                <AuditTimeline type="inspection" id={ins.id} />
              </div>
            </div>

            <Modal open={actionFor !== null} onOpenChange={(o) => !o && setActionFor(null)} title="Action for failed item" description={actionFor?.item.question} wide>
              {actionFor?.id ? <NewActionForm source={{ inspection_answer_id: actionFor.id }} siteId={ins.site.id} onDone={() => setActionFor(null)} /> : null}
            </Modal>
            <TextDialog
              open={hazardFor !== null}
              onClose={() => setHazardFor(null)}
              title="Raise a hazard from this finding"
              description={hazardFor?.item.question}
              fieldLabel="Hazard description"
              min={15}
              submitLabel="Raise hazard"
              onSubmit={async (text) => {
                const h = await api<Hazard>("/hazards", {
                  method: "POST",
                  body: {
                    site_id: ins.site.id,
                    title: `${hazardFor!.item.question.slice(0, 120)} (${ins.reference})`,
                    category: "other",
                    location: ins.area,
                    description: text,
                    observed_at: new Date().toISOString(),
                    inspection_answer_id: hazardFor!.id,
                    submit: true,
                  },
                });
                await qc.invalidateQueries();
                toast.success(`${h.reference} raised and linked`);
              }}
            />
            <TextDialog
              open={disposeFor !== null}
              onClose={() => setDisposeFor(null)}
              title="HSE disposition"
              description="Record why no action or hazard is needed for this failed item."
              fieldLabel="Disposition note"
              min={10}
              submitLabel="Save disposition"
              onSubmit={async (note) => {
                await api(`/inspections/${ins.id}/answers/${disposeFor!.item.id}/disposition`, { method: "POST", body: { note } });
                await qc.invalidateQueries();
                toast.success("Disposition recorded");
              }}
            />
          </>
        );
      }}
    </RecordState>
  );
}
