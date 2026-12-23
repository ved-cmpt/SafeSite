import { zodResolver } from "@hookform/resolvers/zod";
import { useQuery } from "@tanstack/react-query";
import { ShieldCheck } from "lucide-react";
import { useState } from "react";
import { Controller, useForm, useWatch } from "react-hook-form";
import { z } from "zod";

import { useMe } from "@/app/session";
import { Modal } from "@/components/Dialog";
import { RiskChip, RiskMatrix } from "@/components/Risk";
import { Button, Card, CardHeader, ErrorState, Field, InlineError, Select, Skeleton, Textarea } from "@/components/ui";
import { api, isApiError } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { CONTROL_TYPES, LIKELIHOOD, SEVERITY, bandFor } from "@/lib/labels";
import { useWrite } from "@/lib/mutations";
import type { Assessment } from "@/lib/types";

const schema = z.object({
  kind: z.enum(["initial", "residual"]),
  likelihood: z.number({ error: "Pick a cell in the matrix" }).int().min(1).max(5),
  severity: z.number({ error: "Pick a cell in the matrix" }).int().min(1).max(5),
  rationale: z.string().trim().min(10, "Explain the rating in at least 10 characters").max(1000),
  control_type: z.string().min(1, "Choose a control type"),
  control_description: z.string().max(4000),
});
type FormValues = z.infer<typeof schema>;

function AssessForm({ base, onDone }: { base: string; onDone: () => void }) {
  const me = useMe();
  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { kind: "initial", rationale: "", control_type: "", control_description: "" },
  });
  const write = useWrite<FormValues>({ path: `${base}/assessments`, success: "Risk rating saved", onSuccess: onDone });
  const l = useWatch({ control: form.control, name: "likelihood" });
  const s = useWatch({ control: form.control, name: "severity" });
  const score = l && s ? l * s : null;
  const band = score ? bandFor(score) : null;
  const err = form.formState.errors;
  const serverError = write.error && isApiError(write.error) ? write.error.message : null;

  return (
    <form
      id="assess-form"
      noValidate
      onSubmit={form.handleSubmit((v) => write.mutate(v))}
      className="space-y-4"
    >
      <Controller
        control={form.control}
        name="likelihood"
        render={() => (
          <fieldset>
            <legend className="mb-2 text-[13px] font-medium text-ink">
              Likelihood × severity <span className="text-danger" aria-hidden>*</span>
            </legend>
            <RiskMatrix
              likelihood={l}
              severity={s}
              onPick={(li, se) => {
                form.setValue("likelihood", li, { shouldValidate: true });
                form.setValue("severity", se, { shouldValidate: true });
              }}
            />
            {err.likelihood || err.severity ? <p className="mt-1 text-xs font-medium text-danger">Pick a cell in the matrix</p> : null}
          </fieldset>
        )}
      />
      <div aria-live="polite" className="flex items-center gap-3 rounded-md bg-canvas px-3 py-2 text-[13px]">
        {score && band ? (
          <>
            <RiskChip band={band} score={score} />
            <span className="text-muted">
              {LIKELIHOOD[l - 1]} × {SEVERITY[s - 1]}
              {(band === "high" || band === "critical") && me.user.role !== "hse_coordinator" ? " · will need HSE review" : ""}
            </span>
          </>
        ) : (
          <span className="text-muted">Select a cell to see the score. The server calculates the final score.</span>
        )}
      </div>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Field id="kind" label="Assessment" required>
          <Select id="kind" {...form.register("kind")}>
            <option value="initial">Initial (before controls)</option>
            <option value="residual">Residual (after controls)</option>
          </Select>
        </Field>
        <Field id="control_type" label="Control type" required error={err.control_type?.message}>
          <Select id="control_type" aria-invalid={Boolean(err.control_type)} {...form.register("control_type")}>
            <option value="">Choose…</option>
            {Object.entries(CONTROL_TYPES).map(([v, t]) => (
              <option key={v} value={v}>
                {t}
              </option>
            ))}
          </Select>
        </Field>
      </div>
      <Field id="rationale" label="Rationale" required error={err.rationale?.message}>
        <Textarea id="rationale" aria-invalid={Boolean(err.rationale)} rows={3} {...form.register("rationale")} />
      </Field>
      <Field id="control_description" label="Controls in place or proposed">
        <Textarea id="control_description" rows={2} {...form.register("control_description")} />
      </Field>
      <InlineError message={serverError} />
      <div className="flex justify-end gap-2">
        <Button onClick={onDone}>Cancel</Button>
        <Button type="submit" variant="primary" loading={write.isPending}>
          Save rating
        </Button>
      </div>
    </form>
  );
}

function RatingTile({ kind, a }: { kind: "initial" | "residual"; a: Assessment | undefined }) {
  const title = kind === "initial" ? "Initial · before controls" : "Residual · after controls";
  return (
    <section aria-label={title} className="min-w-0 rounded-md border border-line p-3" data-testid={`rating-${kind}`}>
      <p className="text-xs font-medium tracking-wide text-muted uppercase">{title}</p>
      {a ? (
        <>
          <div className="mt-1.5 flex flex-wrap items-center gap-2">
            <RiskChip band={a.band} score={a.score} pending={a.review_status === "proposed" && (a.band === "high" || a.band === "critical")} />
            <span className="text-[13px] text-ink">
              {a.likelihood_label} × {a.severity_label}
            </span>
          </div>
          <p className="mt-1.5 text-[13px] text-ink">{a.rationale}</p>
          <p className="mt-1 text-xs text-muted">
            <span className="font-medium text-ink">{CONTROL_TYPES[a.control_type] ?? a.control_type} control</span>
            {a.control_description ? `: ${a.control_description}` : ""}
          </p>
          <p className="mt-1 text-xs text-muted">
            {a.assessor.name} · {formatDateTime(a.created_at)}
          </p>
        </>
      ) : (
        <>
          <div className="mt-1.5">
            <RiskChip band={null} />
          </div>
          <p className="mt-1.5 text-xs text-muted">
            {kind === "initial" ? "No rating before controls yet. Unassessed is not the same as low." : "No rating after controls yet. Unassessed is not the same as low."}
          </p>
        </>
      )}
    </section>
  );
}

export function RiskPanel({ base, canAssess }: { base: string; canAssess: boolean }) {
  const me = useMe();
  const [open, setOpen] = useState(false);
  const history = useQuery({ queryKey: [base, "assessments"], queryFn: () => api<Assessment[]>(`${base}/assessments`) });
  const review = useWrite<{ id: string }>({ path: (b) => `${base}/assessments/${b.id}/review`, success: "Rating reviewed" });

  return (
    <Card aria-labelledby="risk-title">
      <CardHeader
        id="risk-title"
        title="Risk assessment"
        actions={
          canAssess ? (
            <Button size="sm" onClick={() => setOpen(true)}>
              Rate risk
            </Button>
          ) : null
        }
      />
      {history.isPending ? <Skeleton rows={2} /> : null}
      {history.isError ? <ErrorState error={history.error} onRetry={() => void history.refetch()} /> : null}
      {history.data ? (
        <div className="grid grid-cols-1 gap-2 px-4 pb-3 sm:grid-cols-2">
          <RatingTile kind="initial" a={history.data.find((a) => a.kind === "initial")} />
          <RatingTile kind="residual" a={history.data.find((a) => a.kind === "residual")} />
        </div>
      ) : null}
      {history.data && history.data.length > 0 ? (
        <ol className="divide-y divide-line border-t border-line" aria-label="Rating history, newest first">
          {history.data.map((a, i) => (
            <li key={a.id} className="px-4 py-3">
              <div className="flex flex-wrap items-center gap-2">
                <RiskChip band={a.band} score={a.score} pending={a.review_status === "proposed" && (a.band === "high" || a.band === "critical")} />
                <span className="text-[13px] text-ink">
                  {a.likelihood_label} × {a.severity_label}
                </span>
                <span className="text-xs text-muted">· {a.kind === "residual" ? "Residual" : "Initial"}</span>
                {i === 0 ? <span className="rounded-sm bg-hover px-1.5 text-[11px] font-medium text-muted">Current</span> : null}
              </div>
              <p className="mt-1.5 text-[13px] text-ink">{a.rationale}</p>
              {a.control_description ? <p className="mt-1 text-xs text-muted">Controls: {a.control_description}</p> : null}
              <p className="mt-1 text-xs text-muted">
                {a.assessor.name} · {formatDateTime(a.created_at)} · {CONTROL_TYPES[a.control_type] ?? a.control_type} control
                {a.reviewed_by ? (
                  <>
                    {" "}
                    · <ShieldCheck className="inline size-3.5 align-[-2px]" aria-hidden /> Reviewed by {a.reviewed_by.name}
                  </>
                ) : null}
              </p>
              {i === 0 && a.review_status === "proposed" && me.permissions.close_records ? (
                <Button size="sm" variant="dark" className="mt-2" loading={review.isPending} onClick={() => review.mutate({ id: a.id })}>
                  <ShieldCheck className="size-3.5" aria-hidden /> Confirm rating as HSE
                </Button>
              ) : null}
            </li>
          ))}
        </ol>
      ) : null}
      <p className="border-t border-line px-4 py-2 text-[11.5px] text-muted">Illustrative 5×5 matrix. Earlier ratings are kept, never replaced.</p>
      <Modal open={open} onOpenChange={setOpen} title="Rate risk" description="Likelihood (rows) × severity (columns). Score bands: 1–4 low, 5–9 moderate, 10–16 high, 20–25 critical." wide>
        {open ? <AssessForm base={base} onDone={() => setOpen(false)} /> : null}
      </Modal>
    </Card>
  );
}
