import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Pencil, ShieldAlert } from "lucide-react";
import { useState, type ReactNode } from "react";
import { useForm } from "react-hook-form";
import { Link, useParams } from "react-router";

import { useToast } from "@/app/toast";
import { ConfirmDialog, Modal } from "@/components/Dialog";
import { Badge, Button, Card, CardHeader, Field, InlineError, Input, KeyValue, Prose, Select, StatusBadge, Textarea } from "@/components/ui";
import { DueCell } from "@/features/actions/ActionList";
import { AuditTimeline, EvidenceList } from "@/features/shared/History";
import { useSiteUsers } from "@/features/shared/LinkedActions";
import { Notice, RecordHeader, RecordState } from "@/features/shared/RecordLayout";
import { api, isApiError } from "@/lib/api";
import { formatDate, formatDateTime, localToday } from "@/lib/format";
import { CONTROL_TYPES, PRIORITIES, STATUS_LABELS, label } from "@/lib/labels";
import { conflictMessage, useWrite } from "@/lib/mutations";
import type { Action, Page } from "@/lib/types";

const SOURCE_PATH = { hazard: "/app/hazards/", incident: "/app/incidents/", inspection: "/app/inspections/" } as const;

function useTransition(a: Action) {
  const qc = useQueryClient();
  const toast = useToast();
  return async (action: string, extra: Record<string, unknown> = {}, success?: string) => {
    try {
      await api(`/actions/${a.id}/transitions`, { method: "POST", body: { action, expected_version: a.version, ...extra } });
      await qc.invalidateQueries();
      if (success) toast.success(success);
    } catch (err) {
      await qc.invalidateQueries();
      throw new Error(conflictMessage(err), { cause: err });
    }
  };
}

function SubmitForm({ a, onDone }: { a: Action; onDone: () => void }) {
  const run = useTransition(a);
  const form = useForm({ defaultValues: { completion_note: "", evidence_reference: "" } });
  const [error, setError] = useState<string | null>(null);
  return (
    <form
      noValidate
      onSubmit={form.handleSubmit(async (v) => {
        if (v.completion_note.trim().length < 10) {
          form.setError("completion_note", { message: "Describe what was done (at least 10 characters)" });
          return;
        }
        try {
          await run("submit", v, `${a.reference} sent for verification`);
          onDone();
        } catch (err) {
          setError((err as Error).message);
        }
      })}
      className="space-y-4"
    >
      <Field id="note" label="What was done" required error={form.formState.errors.completion_note?.message}>
        <Textarea id="note" rows={4} aria-invalid={Boolean(form.formState.errors.completion_note)} {...form.register("completion_note")} />
      </Field>
      <Field id="evidence" label="Evidence reference" hint="Photo or document reference, e.g. IMG-2231. The demo stores no files.">
        <Input id="evidence" {...form.register("evidence_reference")} />
      </Field>
      <InlineError message={error} />
      <div className="flex justify-end gap-2">
        <Button onClick={onDone}>Cancel</Button>
        <Button type="submit" variant="primary" loading={form.formState.isSubmitting}>
          Submit for verification
        </Button>
      </div>
    </form>
  );
}

function CancelForm({ a, onDone }: { a: Action; onDone: () => void }) {
  const run = useTransition(a);
  const siblings = useQuery({
    queryKey: ["actions", "siblings", a.id],
    queryFn: () => api<Page<Action>>("/actions", { query: { [`${a.source.type}_id`]: a.source.id, status: "open", page_size: 100 } }),
  });
  const options = (siblings.data?.items ?? []).filter((x) => x.id !== a.id && x.source.finding_id === a.source.finding_id);
  const form = useForm({ defaultValues: { reason: "", replacement_action_id: "" } });
  const [error, setError] = useState<string | null>(null);
  return (
    <form
      noValidate
      onSubmit={form.handleSubmit(async (v) => {
        if (v.reason.trim().length < 10) {
          form.setError("reason", { message: "At least 10 characters" });
          return;
        }
        try {
          await run("cancel", { reason: v.reason, replacement_action_id: v.replacement_action_id || null }, `${a.reference} cancelled`);
          onDone();
        } catch (err) {
          setError((err as Error).message);
        }
      })}
      className="space-y-4"
    >
      <Field id="c-reason" label="Why cancel" required error={form.formState.errors.reason?.message}>
        <Textarea id="c-reason" rows={3} {...form.register("reason")} />
      </Field>
      <Field id="c-repl" label="Replaced by" hint="Without a replacement, only an HSE coordinator can cancel a required action.">
        <Select id="c-repl" {...form.register("replacement_action_id")}>
          <option value="">No replacement</option>
          {options.map((o) => (
            <option key={o.id} value={o.id}>
              {o.reference} · {o.title}
            </option>
          ))}
        </Select>
      </Field>
      <InlineError message={error} />
      <div className="flex justify-end gap-2">
        <Button onClick={onDone}>Back</Button>
        <Button type="submit" variant="danger" loading={form.formState.isSubmitting}>
          Cancel action
        </Button>
      </div>
    </form>
  );
}

function EditForm({ a, onDone }: { a: Action; onDone: () => void }) {
  const users = useSiteUsers(a.site.id);
  const form = useForm({ defaultValues: { title: a.title, description: a.description, owner_id: a.owner.id, due_date: a.due_date, priority: a.priority, control_type: a.control_type } });
  const write = useWrite<Record<string, unknown>>({ method: "PATCH", path: `/actions/${a.id}`, success: "Action updated", onSuccess: onDone });
  const fe = (k: string) => (write.error && isApiError(write.error) ? write.error.fieldErrors[k] : undefined);
  return (
    <form noValidate onSubmit={form.handleSubmit((v) => write.mutate({ ...v, expected_version: a.version }))} className="space-y-4">
      <Field id="ed-title" label="Title" required error={fe("title")}>
        <Input id="ed-title" {...form.register("title")} />
      </Field>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Field id="ed-owner" label="Owner" required error={fe("owner_id")}>
          <Select id="ed-owner" {...form.register("owner_id")}>
            {(users.data ?? []).map((u) => (
              <option key={u.id} value={u.id}>
                {u.display_name} · {u.role_label}
              </option>
            ))}
          </Select>
        </Field>
        <Field id="ed-due" label="Due date" required error={fe("due_date")}>
          <Input id="ed-due" type="date" min={localToday()} {...form.register("due_date")} />
        </Field>
        <Field id="ed-pri" label="Priority" required>
          <Select id="ed-pri" {...form.register("priority")}>
            {Object.entries(PRIORITIES).map(([v, t]) => (
              <option key={v} value={v}>
                {t}
              </option>
            ))}
          </Select>
        </Field>
        <Field id="ed-ctl" label="Control type" required>
          <Select id="ed-ctl" {...form.register("control_type")}>
            {Object.entries(CONTROL_TYPES).map(([v, t]) => (
              <option key={v} value={v}>
                {t}
              </option>
            ))}
          </Select>
        </Field>
      </div>
      <Field id="ed-desc" label="Details">
        <Textarea id="ed-desc" rows={3} {...form.register("description")} />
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

function Step({ done, active, title, children }: { done: boolean; active: boolean; title: string; children?: ReactNode }) {
  return (
    <li className="flex gap-3">
      <span
        aria-hidden
        className={
          done
            ? "mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-full bg-ok text-white"
            : active
              ? "mt-0.5 size-5 shrink-0 rounded-full border-2 border-navy-900 bg-signal"
              : "mt-0.5 size-5 shrink-0 rounded-full border-2 border-line-strong bg-surface"
        }
      >
        {done ? <CheckCircle2 className="size-3.5" /> : null}
      </span>
      <div className="min-w-0 pb-3">
        <p className={active || done ? "text-[13px] font-medium text-ink" : "text-[13px] text-muted"}>
          {title}
          <span className="sr-only">{done ? " (done)" : active ? " (current)" : ""}</span>
        </p>
        {children ? <div className="mt-0.5 text-xs text-muted">{children}</div> : null}
      </div>
    </li>
  );
}

export default function ActionDetail() {
  const { id = "" } = useParams();
  const q = useQuery({ queryKey: ["action", id], queryFn: () => api<Action>(`/actions/${id}`) });
  const [dialog, setDialog] = useState<null | "submit" | "cancel" | "edit" | "reject" | "verify" | "reopen">(null);
  const [startBusy, setStartBusy] = useState(false);
  const toast = useToast();

  return (
    <RecordState query={q}>
      {() => {
        const a = q.data!;
        const run = (action: string, extra: Record<string, unknown> = {}, success?: string) =>
          api(`/actions/${a.id}/transitions`, { method: "POST", body: { action, expected_version: a.version, ...extra } }).then(() => success);
        const allowed = new Set(a.allowed_transitions);
        const order = ["open", "in_progress", "submitted", "verified"];
        const at = order.indexOf(a.status);
        return (
          <>
            <RecordHeader
              busy={q.isFetching}
              back={{ to: "/app/actions", label: "Actions" }}
              reference={a.reference}
              title={a.title}
              badges={
                <>
                  <StatusBadge status={a.status} kind="action" />
                  {a.is_overdue ? <Badge tone="danger">Overdue {a.days_overdue}d</Badge> : null}
                  {!a.required ? <Badge>Optional</Badge> : null}
                </>
              }
              meta={
                <>
                  From{" "}
                  <Link to={SOURCE_PATH[a.source.type] + a.source.id} className="font-medium text-link hover:underline">
                    <span className="ref-id">{a.source.reference}</span> {a.source.title}
                  </Link>{" "}
                  · {a.site.name}
                </>
              }
              actions={
                <>
                  {a.can_edit ? (
                    <Button onClick={() => setDialog("edit")}>
                      <Pencil className="size-4" aria-hidden /> Edit
                    </Button>
                  ) : null}
                  {allowed.has("start") ? (
                    <Button
                      variant="primary"
                      loading={startBusy}
                      onClick={async () => {
                        setStartBusy(true);
                        try {
                          await run("start");
                          await q.refetch();
                          toast.success("Action started");
                        } catch (err) {
                          toast.error(conflictMessage(err));
                          void q.refetch();
                        } finally {
                          setStartBusy(false);
                        }
                      }}
                    >
                      Start work
                    </Button>
                  ) : null}
                  {allowed.has("submit") ? (
                    <Button variant="primary" onClick={() => setDialog("submit")}>
                      Submit for verification
                    </Button>
                  ) : null}
                  {allowed.has("verify") ? (
                    <Button variant="primary" onClick={() => setDialog("verify")}>
                      Verify
                    </Button>
                  ) : null}
                  {allowed.has("reject") ? <Button onClick={() => setDialog("reject")}>Reject</Button> : null}
                  {allowed.has("reopen") ? <Button onClick={() => setDialog("reopen")}>Reopen</Button> : null}
                  {allowed.has("cancel") ? (
                    <Button variant="danger" onClick={() => setDialog("cancel")}>
                      Cancel action
                    </Button>
                  ) : null}
                </>
              }
            />
            {a.verification_block_reason && a.status === "submitted" ? (
              <Notice>
                <ShieldAlert className="mr-1.5 inline size-4 align-[-3px]" aria-hidden />
                {a.verification_block_reason}
              </Notice>
            ) : null}
            {a.rejection_reason && a.status === "in_progress" ? <Notice>Verification rejected: {a.rejection_reason}</Notice> : null}
            {a.status === "canceled" ? (
              <Notice tone="info">
                Cancelled{a.cancel_disposition === "replaced" ? " and replaced by another action" : " by HSE disposition"}: {a.cancel_reason}
              </Notice>
            ) : null}

            <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_380px]">
              <div className="space-y-4">
                <Card aria-labelledby="act-title">
                  <CardHeader id="act-title" title="Details" />
                  <div className="space-y-4 p-4">
                    {a.description ? <Prose>{a.description}</Prose> : <p className="text-[13px] text-muted">No further description.</p>}
                    <KeyValue
                      items={[
                        ["Owner", a.owner.name],
                        ["Due", <DueCell key="due" a={a} />],
                        ["Priority", label(PRIORITIES, a.priority)],
                        ["Control type", label(CONTROL_TYPES, a.control_type)],
                        ["Assigned by", `${a.created_by.name} · ${formatDate(a.created_at)}`],
                        ["Source status", label(STATUS_LABELS, a.source.status)],
                      ]}
                    />
                  </div>
                </Card>
                {a.completion_note ? (
                  <Card aria-labelledby="done-title">
                    <CardHeader id="done-title" title="Completion" />
                    <div className="space-y-3 p-4">
                      <Prose>{a.completion_note}</Prose>
                      <KeyValue
                        items={[
                          ["Completed by", a.completed_by?.name],
                          ["Submitted", formatDateTime(a.submitted_at)],
                          ["Evidence", a.evidence_reference],
                          ["Verified by", a.verifier ? `${a.verifier.name} · ${formatDateTime(a.verified_at)}` : ""],
                        ]}
                      />
                    </div>
                  </Card>
                ) : null}
                <EvidenceList parentId={a.id} />
              </div>
              <div className="space-y-4">
                <Card aria-labelledby="progress-title">
                  <CardHeader id="progress-title" title="Progress" />
                  <ol className="px-4 pt-3">
                    <Step done={at > 0} active={at === 0} title="Assigned">{a.owner.name}</Step>
                    <Step done={at > 1} active={at === 1} title="In progress" />
                    <Step done={at > 2} active={at === 2} title="Completed, awaiting verification">
                      {a.completed_by ? `by ${a.completed_by.name}` : null}
                    </Step>
                    <Step done={at === 3} active={false} title="Independently verified">
                      {a.verifier ? `by ${a.verifier.name}` : "HSE, not the owner or completer"}
                    </Step>
                  </ol>
                </Card>
                <AuditTimeline type="action" id={a.id} />
              </div>
            </div>

            <Modal open={dialog === "submit"} onOpenChange={(o) => !o && setDialog(null)} title="Submit for verification" description="An HSE coordinator who did not complete the work will verify it.">
              {dialog === "submit" ? <SubmitForm a={a} onDone={() => setDialog(null)} /> : null}
            </Modal>
            <Modal open={dialog === "cancel"} onOpenChange={(o) => !o && setDialog(null)} title={`Cancel ${a.reference}`}>
              {dialog === "cancel" ? <CancelForm a={a} onDone={() => setDialog(null)} /> : null}
            </Modal>
            <Modal open={dialog === "edit"} onOpenChange={(o) => !o && setDialog(null)} title={`Edit ${a.reference}`} wide>
              {dialog === "edit" ? <EditForm a={a} onDone={() => setDialog(null)} /> : null}
            </Modal>
            <ActionConfirm
              open={dialog === "verify"}
              onClose={() => setDialog(null)}
              title={`Verify ${a.reference}?`}
              description="Confirm the fix is in place and effective. This is recorded with your name."
              label="Verify"
              onConfirm={() => run("verify", {}, `${a.reference} verified`)}
              refetch={q.refetch}
            />
            <ActionConfirm
              open={dialog === "reject"}
              onClose={() => setDialog(null)}
              title="Reject verification"
              description="The action goes back to the owner with your reason."
              label="Reject"
              reasonLabel="What still needs doing"
              onConfirm={(reason) => run("reject", { reason }, "Sent back to the owner")}
              refetch={q.refetch}
            />
            <ActionConfirm
              open={dialog === "reopen"}
              onClose={() => setDialog(null)}
              title={`Reopen ${a.reference}?`}
              label="Reopen"
              reasonLabel="Why reopen"
              onConfirm={(reason) => run("reopen", { reason }, "Action reopened")}
              refetch={q.refetch}
            />
          </>
        );
      }}
    </RecordState>
  );
}

function ActionConfirm({
  open,
  onClose,
  title,
  description,
  label: text,
  reasonLabel,
  onConfirm,
  refetch,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  description?: string;
  label: string;
  reasonLabel?: string;
  onConfirm: (reason: string) => Promise<string | undefined>;
  refetch: () => unknown;
}) {
  const qc = useQueryClient();
  const toast = useToast();
  return (
    <ConfirmDialog
      open={open}
      onOpenChange={(o) => !o && onClose()}
      title={title}
      description={description}
      confirmLabel={text}
      reasonLabel={reasonLabel}
      reasonRequired={Boolean(reasonLabel)}
      tone="dark"
      onConfirm={async (reason) => {
        try {
          const message = await onConfirm(reason);
          await qc.invalidateQueries();
          if (message) toast.success(message);
        } catch (err) {
          void refetch();
          throw new Error(conflictMessage(err), { cause: err });
        }
      }}
    />
  );
}
