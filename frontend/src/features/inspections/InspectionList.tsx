import { zodResolver } from "@hookform/resolvers/zod";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { CalendarPlus, Download } from "lucide-react";
import { useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { Link, useNavigate } from "react-router";
import { z } from "zod";

import { useMe, useSiteFilter } from "@/app/session";
import { DataList, Pagination } from "@/components/DataList";
import { Modal } from "@/components/Dialog";
import { Button, Card, EmptyState, ErrorState, Field, InlineError, Input, PageHeader, RefId, Select, Skeleton, StatusBadge, buttonClass } from "@/components/ui";
import { SearchBox, Segments, Toolbar, useListState } from "@/features/shared/listing";
import { api, downloadUrl, isApiError } from "@/lib/api";
import { formatDate, localToday } from "@/lib/format";
import { useWrite } from "@/lib/mutations";
import type { Inspection, Page, Template, User } from "@/lib/types";

const schema = z.object({
  site_id: z.string().min(1, "Choose a site"),
  template_id: z.string().min(1, "Choose a template"),
  inspector_id: z.string().min(1, "Choose an inspector"),
  area: z.string().trim().min(2, "Name the area").max(140),
  scheduled_for: z.string().min(1, "Choose a date"),
});
type Values = z.infer<typeof schema>;

function ScheduleForm({ onDone }: { onDone: (i: Inspection) => void }) {
  const me = useMe();
  const { siteId } = useSiteFilter();
  const sites = me.sites.filter((s) => s.status === "active");
  const templates = useQuery({ queryKey: ["templates"], queryFn: () => api<Template[]>("/inspection-templates") });
  const users = useQuery({ queryKey: ["users"], queryFn: () => api<User[]>("/users") });
  const form = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { site_id: sites.some((s) => s.id === siteId) ? siteId : "", template_id: "", inspector_id: me.user.id, area: "", scheduled_for: localToday() },
  });
  const site = useWatch({ control: form.control, name: "site_id" });
  const inspectors = (users.data ?? []).filter((u) => u.active && (u.role === "supervisor" || u.role === "hse_coordinator") && (!site || u.site_ids.includes(site)));
  const write = useWrite<Values, Inspection>({ path: "/inspections", success: (i) => `${i.reference} scheduled`, onSuccess: onDone });
  const err = form.formState.errors;
  const fe = (k: string) => (write.error && isApiError(write.error) ? write.error.fieldErrors[k] : undefined);
  return (
    <form noValidate onSubmit={form.handleSubmit((v) => write.mutate(v))} className="space-y-4">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Field id="s-site" label="Site" required error={err.site_id?.message ?? fe("site_id")}>
          <Select id="s-site" {...form.register("site_id")}>
            <option value="">Choose…</option>
            {sites.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </Select>
        </Field>
        <Field id="s-tpl" label="Template" required error={err.template_id?.message}>
          <Select id="s-tpl" {...form.register("template_id")}>
            <option value="">Choose…</option>
            {(templates.data ?? []).map((t) => (
              <option key={t.id} value={t.id}>
                {t.title} (v{t.published_version})
              </option>
            ))}
          </Select>
        </Field>
        <Field id="s-insp" label="Inspector" required error={err.inspector_id?.message ?? fe("inspector_id")}>
          <Select id="s-insp" {...form.register("inspector_id")}>
            <option value="">Choose…</option>
            {inspectors.map((u) => (
              <option key={u.id} value={u.id}>
                {u.display_name}
              </option>
            ))}
          </Select>
        </Field>
        <Field id="s-date" label="Date" required error={err.scheduled_for?.message ?? fe("scheduled_for")}>
          <Input id="s-date" type="date" {...form.register("scheduled_for")} />
        </Field>
      </div>
      <Field id="s-area" label="Area" required error={err.area?.message}>
        <Input id="s-area" placeholder="e.g. Level 2 and scaffold, east elevation" {...form.register("area")} />
      </Field>
      <p className="text-xs text-muted">The inspection keeps a snapshot of the template version in use today. Later template edits never change it.</p>
      <InlineError message={write.error && isApiError(write.error) && !Object.keys(write.error.fieldErrors).length ? write.error.message : null} />
      <div className="flex justify-end">
        <Button type="submit" variant="primary" loading={write.isPending}>
          Schedule
        </Button>
      </div>
    </form>
  );
}

export default function InspectionList() {
  const me = useMe();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const list = useListState({ status: "open" });
  const query = list.query(["status", "q"]);
  const q = useQuery({ queryKey: ["inspections", query], queryFn: () => api<Page<Inspection>>("/inspections", { query }), placeholderData: keepPreviousData });

  return (
    <>
      <PageHeader
        title="Inspections"
        meta={q.data ? `${q.data.total} inspections` : " "}
        actions={
          <>
            {me.permissions.export ? (
              <a href={downloadUrl("/exports/inspections", query)} className={buttonClass("secondary")} download>
                <Download className="size-4" aria-hidden /> Export CSV
              </a>
            ) : null}
            {me.permissions.schedule_inspections ? (
              <Button variant="primary" onClick={() => setOpen(true)}>
                <CalendarPlus className="size-4" aria-hidden /> Schedule
              </Button>
            ) : null}
          </>
        }
      />
      <Card>
        <Toolbar>
          <Segments
            label="Status"
            value={list.get("status")}
            onChange={(v) => list.set({ status: v })}
            options={[
              ["open", "Open"],
              ["closed", "Closed"],
              ["", "All"],
            ]}
          />
          <SearchBox value={list.get("q")} onChange={(v) => list.set({ q: v })} placeholder="Search reference or area" />
        </Toolbar>
        {q.isPending ? <Skeleton rows={6} /> : null}
        {q.isError ? <ErrorState error={q.error} onRetry={() => void q.refetch()} /> : null}
        {q.data && q.data.items.length === 0 ? <EmptyState title="No inspections">Schedule one from a template.</EmptyState> : null}
        {q.data && q.data.items.length > 0 ? (
          <>
            <DataList
              caption="Inspections"
              rows={q.data.items}
              href={(i) => `/app/inspections/${i.id}`}
              columns={[
                { key: "ref", header: "Ref", className: "w-[100px]", cell: (i) => <Link to={`/app/inspections/${i.id}`} className="ref-id font-semibold text-ink hover:underline">{i.reference}</Link> },
                { key: "tpl", header: "Template", cell: (i) => <span className="line-clamp-1">{i.template.name} <span className="text-muted">v{i.template_version}</span></span> },
                { key: "area", header: "Area", wide: true, cell: (i) => <span className="line-clamp-1 text-muted">{i.area}</span> },
                { key: "site", header: "Site", className: "w-[180px]", cell: (i) => <span className="line-clamp-1 text-muted">{i.site.name}</span> },
                { key: "result", header: "Result", className: "w-[130px]", cell: (i) => (i.summary.pass_percentage === null ? <span className="text-subtle">—</span> : <span className="font-mono">{i.summary.pass_percentage}% <span className="font-sans text-xs text-muted">pass</span>{i.summary.failed ? <span className="ml-1 font-sans text-xs text-danger">· {i.summary.failed} fail</span> : null}</span>) },
                { key: "status", header: "Status", className: "w-[120px]", cell: (i) => <StatusBadge status={i.status} /> },
                { key: "date", header: "Scheduled", className: "w-[110px]", cell: (i) => <span className="text-muted">{formatDate(i.scheduled_for)}</span> },
              ]}
              card={(i) => (
                <Link to={`/app/inspections/${i.id}`} className="block px-4 py-3 active:bg-hover">
                  <div className="flex items-center justify-between gap-2">
                    <RefId>{i.reference}</RefId>
                    <StatusBadge status={i.status} />
                  </div>
                  <p className="mt-1 text-[14px] font-medium text-ink">{i.template.name}</p>
                  <p className="mt-0.5 text-xs text-muted">
                    {i.area} · {i.site.name} · {formatDate(i.scheduled_for)}
                  </p>
                </Link>
              )}
            />
            <Pagination page={q.data.page} pageSize={q.data.page_size} total={q.data.total} onPage={(p) => list.set({ page: String(p) })} />
          </>
        ) : null}
      </Card>
      <Modal open={open} onOpenChange={setOpen} title="Schedule an inspection" wide>
        {open ? <ScheduleForm onDone={(i) => navigate(`/app/inspections/${i.id}`)} /> : null}
      </Modal>
    </>
  );
}
