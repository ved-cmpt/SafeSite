import { zodResolver } from "@hookform/resolvers/zod";
import { ChevronLeft } from "lucide-react";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router";
import { z } from "zod";

import { useMe, useSiteFilter } from "@/app/session";
import { Button, Card, Field, InlineError, Input, Select, Textarea } from "@/components/ui";
import { isApiError } from "@/lib/api";
import { inputToIso, nowForInput } from "@/lib/format";
import { HAZARD_CATEGORIES } from "@/lib/labels";
import { useWrite } from "@/lib/mutations";
import type { Hazard } from "@/lib/types";

const schema = z.object({
  site_id: z.string().min(1, "Choose a site"),
  title: z.string().trim().min(5, "Describe the hazard in at least 5 characters").max(140, "Keep the title under 140 characters"),
  category: z.string().min(1, "Choose a category"),
  location: z.string().max(140),
  observed_at: z
    .string()
    .min(1, "When did you see it?")
    .refine((v) => new Date(v).getTime() <= Date.now() + 5 * 60_000, "Can't be in the future"),
  description: z.string().trim().min(15, "Add a little more detail (at least 15 characters)").max(4000),
  immediate_controls: z.string().max(4000),
  suggested_follow_up: z.string().max(4000),
});
type Values = z.infer<typeof schema>;

export default function HazardNew() {
  const me = useMe();
  const { siteId } = useSiteFilter();
  const navigate = useNavigate();
  const sites = me.sites.filter((s) => s.status === "active");
  const form = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: {
      site_id: sites.some((s) => s.id === siteId) ? siteId : sites.length === 1 ? sites[0]!.id : "",
      title: "",
      category: "",
      location: "",
      observed_at: nowForInput(),
      description: "",
      immediate_controls: "",
      suggested_follow_up: "",
    },
  });
  const write = useWrite<Record<string, unknown>, Hazard>({
    path: "/hazards",
    success: (h) => (h.status === "draft" ? `Draft ${h.reference} saved` : `${h.reference} reported. Your site team has been notified.`),
    onSuccess: (h) => navigate(`/app/hazards/${h.id}`),
  });
  const err = form.formState.errors;
  const serverField = (k: string) => (write.error && isApiError(write.error) ? write.error.fieldErrors[k] : undefined);
  const generalError = write.error && isApiError(write.error) && Object.keys(write.error.fieldErrors).length === 0 ? write.error.message : null;

  function submit(asDraft: boolean) {
    return form.handleSubmit((v) => write.mutate({ ...v, observed_at: inputToIso(v.observed_at), submit: !asDraft }))();
  }

  if (!me.permissions.report) {
    return (
      <Card className="p-6">
        <p className="text-[14px] text-ink">Administrators manage the workspace and don't file reports. Switch to another persona to report a hazard.</p>
      </Card>
    );
  }

  return (
    <div className="mx-auto max-w-2xl">
      <Link to="/app/hazards" className="mb-3 inline-flex items-center gap-1 text-[13px] text-muted hover:text-ink">
        <ChevronLeft className="size-4" aria-hidden /> Hazards
      </Link>
      <h1 className="text-xl font-semibold text-ink">Report a hazard</h1>
      <p className="mt-1 text-[13px] text-muted">Title, site, category, a short description and the time are required. If anyone is in immediate danger, stop work and call for help first.</p>

      <form
        noValidate
        onSubmit={(e) => {
          e.preventDefault();
          void submit(false);
        }}
        className="mt-5 space-y-5"
      >
        <Card className="space-y-4 p-4 sm:p-5">
          <Field id="title" label="What did you see?" required error={err.title?.message ?? serverField("title")}>
            <Input id="title" autoComplete="off" placeholder="e.g. Unguarded floor opening near stair 2" aria-invalid={Boolean(err.title)} aria-describedby={err.title ? "title-error" : undefined} {...form.register("title")} />
          </Field>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Field id="site_id" label="Site" required error={err.site_id?.message ?? serverField("site_id")}>
              <Select id="site_id" aria-invalid={Boolean(err.site_id)} {...form.register("site_id")}>
                <option value="">Choose…</option>
                {sites.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </Select>
            </Field>
            <Field id="category" label="Category" required error={err.category?.message}>
              <Select id="category" aria-invalid={Boolean(err.category)} {...form.register("category")}>
                <option value="">Choose…</option>
                {Object.entries(HAZARD_CATEGORIES).map(([v, t]) => (
                  <option key={v} value={v}>
                    {t}
                  </option>
                ))}
              </Select>
            </Field>
            <Field id="location" label="Where exactly" error={err.location?.message}>
              <Input id="location" placeholder="Level 3, east stair" {...form.register("location")} />
            </Field>
            <Field id="observed_at" label="When" required error={err.observed_at?.message ?? serverField("observed_at")}>
              <Input id="observed_at" type="datetime-local" aria-invalid={Boolean(err.observed_at)} {...form.register("observed_at")} />
            </Field>
          </div>
        </Card>
        <Card className="space-y-4 p-4 sm:p-5">
          <Field id="description" label="Describe the problem" required error={err.description?.message ?? serverField("description")}>
            <Textarea id="description" rows={3} placeholder="What could go wrong, and who is exposed?" aria-invalid={Boolean(err.description)} {...form.register("description")} />
          </Field>
          <Field id="immediate_controls" label="What was done right away" hint="e.g. Area barricaded, workers redirected.">
            <Textarea id="immediate_controls" rows={2} {...form.register("immediate_controls")} />
          </Field>
          <Field id="suggested_follow_up" label="Suggested fix">
            <Textarea id="suggested_follow_up" rows={2} {...form.register("suggested_follow_up")} />
          </Field>
        </Card>
        <InlineError message={generalError} />
        <div className="sticky bottom-16 z-10 -mx-4 flex flex-col-reverse gap-2 border-t border-line bg-canvas/95 px-4 py-3 backdrop-blur-sm sm:static sm:mx-0 sm:flex-row sm:justify-end sm:border-0 sm:bg-transparent sm:p-0">
          <Button size="lg" className="sm:h-10" onClick={() => void submit(true)} disabled={write.isPending}>
            Save draft
          </Button>
          <Button type="submit" size="lg" variant="primary" className="sm:h-10" loading={write.isPending}>
            Submit report
          </Button>
        </div>
      </form>
    </div>
  );
}
