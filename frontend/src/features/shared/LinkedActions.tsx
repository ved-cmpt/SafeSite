import { zodResolver } from "@hookform/resolvers/zod";
import { useQuery } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link } from "react-router";
import { z } from "zod";

import { Modal } from "@/components/Dialog";
import { Button, Card, CardHeader, ErrorState, Field, InlineError, Input, Select, Skeleton, StatusBadge, Textarea } from "@/components/ui";
import { api, isApiError } from "@/lib/api";
import { formatDate, localToday } from "@/lib/format";
import { CONTROL_TYPES, PRIORITIES } from "@/lib/labels";
import { useWrite } from "@/lib/mutations";
import type { Action, Page, User } from "@/lib/types";

const schema = z.object({
  title: z.string().trim().min(5, "At least 5 characters").max(140),
  description: z.string().max(4000),
  control_type: z.string().min(1, "Choose a control type"),
  priority: z.enum(["low", "medium", "high", "urgent"]),
  owner_id: z.string().min(1, "Choose an owner"),
  due_date: z.string().min(1, "Choose a due date"),
  required: z.boolean(),
});
type Values = z.infer<typeof schema>;

export type ActionSource = { hazard_id?: string; incident_id?: string; inspection_answer_id?: string };

export function useSiteUsers(siteId: string) {
  return useQuery({
    queryKey: ["users"],
    queryFn: () => api<User[]>("/users"),
    staleTime: 60_000,
    select: (users) => users.filter((u) => u.active && u.role !== "admin" && u.site_ids.includes(siteId)),
  });
}

export function NewActionForm({ source, siteId, onDone }: { source: ActionSource; siteId: string; onDone: (a: Action) => void }) {
  const users = useSiteUsers(siteId);
  const form = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { title: "", description: "", control_type: "", priority: "medium", owner_id: "", due_date: localToday(7), required: true },
  });
  const write = useWrite<Values & ActionSource, Action>({ path: "/actions", success: (a) => `${a.reference} assigned to ${a.owner.name}`, onSuccess: onDone });
  const err = form.formState.errors;
  const fieldErr = (k: string) => (write.error && isApiError(write.error) ? write.error.fieldErrors[k] : undefined);
  const generalError = write.error && isApiError(write.error) && Object.keys(write.error.fieldErrors).length === 0 ? write.error.message : null;

  return (
    <form noValidate onSubmit={form.handleSubmit((v) => write.mutate({ ...v, ...source }))} className="space-y-4">
      <Field id="a-title" label="What needs to be done" required error={err.title?.message ?? fieldErr("title")}>
        <Input id="a-title" aria-invalid={Boolean(err.title)} {...form.register("title")} />
      </Field>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Field id="a-owner" label="Owner" required error={err.owner_id?.message ?? fieldErr("owner_id")}>
          <Select id="a-owner" aria-invalid={Boolean(err.owner_id)} {...form.register("owner_id")}>
            <option value="">{users.isPending ? "Loading…" : "Choose…"}</option>
            {(users.data ?? []).map((u) => (
              <option key={u.id} value={u.id}>
                {u.display_name} · {u.role_label}
              </option>
            ))}
          </Select>
        </Field>
        <Field id="a-due" label="Due date" required error={err.due_date?.message ?? fieldErr("due_date")}>
          <Input id="a-due" type="date" min={localToday()} aria-invalid={Boolean(err.due_date)} {...form.register("due_date")} />
        </Field>
        <Field id="a-control" label="Control type" required error={err.control_type?.message}>
          <Select id="a-control" aria-invalid={Boolean(err.control_type)} {...form.register("control_type")}>
            <option value="">Choose…</option>
            {Object.entries(CONTROL_TYPES).map(([v, t]) => (
              <option key={v} value={v}>
                {t}
              </option>
            ))}
          </Select>
        </Field>
        <Field id="a-priority" label="Priority" required>
          <Select id="a-priority" {...form.register("priority")}>
            {Object.entries(PRIORITIES).map(([v, t]) => (
              <option key={v} value={v}>
                {t}
              </option>
            ))}
          </Select>
        </Field>
      </div>
      <Field id="a-desc" label="Details">
        <Textarea id="a-desc" rows={3} {...form.register("description")} />
      </Field>
      <label className="flex items-start gap-2 text-[13px] text-ink">
        <input type="checkbox" className="mt-0.5 size-4 accent-navy-900" {...form.register("required")} />
        <span>
          Required for closure <span className="block text-xs text-muted">The source record can't close until this action is verified or cancelled.</span>
        </span>
      </label>
      <InlineError message={generalError} />
      <div className="flex justify-end gap-2">
        <Button type="submit" variant="primary" loading={write.isPending}>
          Assign action
        </Button>
      </div>
    </form>
  );
}

export function ActionRow({ a }: { a: Pick<Action, "id" | "reference" | "title" | "status" | "owner" | "due_date" | "is_overdue"> }) {
  return (
    <li className="flex flex-col gap-1 px-4 py-2.5 sm:flex-row sm:items-center sm:gap-3">
      <Link to={`/app/actions/${a.id}`} className="min-w-0 flex-1 text-[13px] text-ink hover:underline">
        <span className="ref-id mr-2 text-muted">{a.reference}</span>
        {a.title}
      </Link>
      <div className="flex items-center gap-2 text-xs text-muted">
        <span>{a.owner.name}</span>
        <span className={a.is_overdue ? "font-semibold text-danger" : undefined}>
          {a.is_overdue ? "Overdue · " : "Due "}
          {formatDate(a.due_date)}
        </span>
        <StatusBadge status={a.status} kind="action" />
      </div>
    </li>
  );
}

export function LinkedActions({ filter, source, siteId, canAdd }: { filter: Record<string, string>; source: ActionSource; siteId: string; canAdd: boolean }) {
  const [open, setOpen] = useState(false);
  const q = useQuery({
    queryKey: ["actions", "linked", filter],
    queryFn: () => api<Page<Action>>("/actions", { query: { ...filter, page_size: 100, sort: "due_date" } }),
  });
  return (
    <Card aria-labelledby="actions-title">
      <CardHeader
        id="actions-title"
        title={`Corrective actions${q.data ? ` (${q.data.total})` : ""}`}
        actions={
          canAdd ? (
            <Button size="sm" onClick={() => setOpen(true)}>
              <Plus className="size-3.5" aria-hidden /> Add action
            </Button>
          ) : null
        }
      />
      {q.isPending ? <Skeleton rows={2} /> : null}
      {q.isError ? <ErrorState error={q.error} onRetry={() => void q.refetch()} /> : null}
      {q.data && q.data.items.length === 0 ? <p className="px-4 py-5 text-[13px] text-muted">No actions yet.</p> : null}
      {q.data && q.data.items.length > 0 ? (
        <ul className="divide-y divide-line">
          {q.data.items.map((a) => (
            <ActionRow key={a.id} a={a} />
          ))}
        </ul>
      ) : null}
      <Modal open={open} onOpenChange={setOpen} title="Add corrective action" description="The owner is notified in their inbox." wide>
        {open ? <NewActionForm source={source} siteId={siteId} onDone={() => setOpen(false)} /> : null}
      </Modal>
    </Card>
  );
}
