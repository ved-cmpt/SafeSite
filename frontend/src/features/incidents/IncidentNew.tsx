import { zodResolver } from "@hookform/resolvers/zod";
import { ChevronLeft } from "lucide-react";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router";
import { z } from "zod";

import { useMe, useSiteFilter } from "@/app/session";
import { Button, Card, Field, InlineError, Input, Select, Textarea } from "@/components/ui";
import { isApiError } from "@/lib/api";
import { inputToIso, nowForInput } from "@/lib/format";
import { INCIDENT_KINDS } from "@/lib/labels";
import { useWrite } from "@/lib/mutations";
import type { Incident } from "@/lib/types";

const schema = z.object({
  site_id: z.string().min(1, "Choose a site"),
  kind: z.string().min(1, "Choose a type"),
  title: z.string().trim().min(5, "At least 5 characters").max(140),
  location: z.string().max(140),
  occurred_at: z
    .string()
    .min(1, "When did it happen?")
    .refine((v) => new Date(v).getTime() <= Date.now() + 5 * 60_000, "Can't be in the future"),
  summary: z.string().trim().min(15, "Describe what happened (at least 15 characters)").max(4000),
  immediate_response: z.string().max(4000),
  potential_consequence: z.string().max(4000),
});
type Values = z.infer<typeof schema>;

export default function IncidentNew() {
  const me = useMe();
  const { siteId } = useSiteFilter();
  const navigate = useNavigate();
  const sites = me.sites.filter((s) => s.status === "active");
  const form = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { site_id: sites.some((s) => s.id === siteId) ? siteId : "", kind: "near_miss", title: "", location: "", occurred_at: nowForInput(), summary: "", immediate_response: "", potential_consequence: "" },
  });
  const write = useWrite<Record<string, unknown>, Incident>({
    path: "/incidents",
    success: (i) => `${i.reference} reported`,
    onSuccess: (i) => navigate(`/app/incidents/${i.id}`),
  });
  const err = form.formState.errors;
  const fe = (k: string) => (write.error && isApiError(write.error) ? write.error.fieldErrors[k] : undefined);

  if (!me.permissions.report) {
    return <Card className="p-6 text-[14px]">Administrators don't file reports. Switch persona to report an incident.</Card>;
  }

  return (
    <div className="mx-auto max-w-2xl">
      <Link to="/app/incidents" className="mb-3 inline-flex items-center gap-1 text-[13px] text-muted hover:text-ink">
        <ChevronLeft className="size-4" aria-hidden /> Incidents
      </Link>
      <h1 className="text-xl font-semibold text-ink">Report an incident or near miss</h1>
      <p className="mt-1 text-[13px] text-muted">This demo is not an emergency system. Get help first, report after.</p>
      <form noValidate onSubmit={form.handleSubmit((v) => write.mutate({ ...v, occurred_at: inputToIso(v.occurred_at), submit: true }))} className="mt-5 space-y-5">
        <Card className="space-y-4 p-4 sm:p-5">
          <Field id="kind" label="Type" required error={err.kind?.message}>
            <Select id="kind" {...form.register("kind")}>
              {Object.entries(INCIDENT_KINDS).map(([v, t]) => (
                <option key={v} value={v}>
                  {t}
                </option>
              ))}
            </Select>
          </Field>
          <Field id="title" label="Short title" required error={err.title?.message ?? fe("title")}>
            <Input id="title" aria-invalid={Boolean(err.title)} {...form.register("title")} />
          </Field>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Field id="site_id" label="Site" required error={err.site_id?.message ?? fe("site_id")}>
              <Select id="site_id" aria-invalid={Boolean(err.site_id)} {...form.register("site_id")}>
                <option value="">Choose…</option>
                {sites.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </Select>
            </Field>
            <Field id="occurred_at" label="When it happened" required error={err.occurred_at?.message ?? fe("occurred_at")}>
              <Input id="occurred_at" type="datetime-local" aria-invalid={Boolean(err.occurred_at)} {...form.register("occurred_at")} />
            </Field>
          </div>
          <Field id="location" label="Where">
            <Input id="location" {...form.register("location")} />
          </Field>
        </Card>
        <Card className="space-y-4 p-4 sm:p-5">
          <Field id="summary" label="What happened" required error={err.summary?.message ?? fe("summary")}>
            <Textarea id="summary" rows={4} aria-invalid={Boolean(err.summary)} {...form.register("summary")} />
          </Field>
          <Field id="immediate_response" label="Immediate response">
            <Textarea id="immediate_response" rows={2} {...form.register("immediate_response")} />
          </Field>
          <Field id="potential_consequence" label="What could have happened">
            <Textarea id="potential_consequence" rows={2} {...form.register("potential_consequence")} />
          </Field>
        </Card>
        <InlineError message={write.error && isApiError(write.error) && !Object.keys(write.error.fieldErrors).length ? write.error.message : null} />
        <div className="flex justify-end">
          <Button type="submit" size="lg" variant="primary" className="w-full sm:h-10 sm:w-auto" loading={write.isPending}>
            Submit report
          </Button>
        </div>
      </form>
    </div>
  );
}
