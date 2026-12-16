import { useQuery } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";

import { useMe } from "@/app/session";
import { ConfirmDialog, Modal } from "@/components/Dialog";
import { Badge, Button, Card, ErrorState, Field, InlineError, Input, PageHeader, Skeleton } from "@/components/ui";
import { api, isApiError } from "@/lib/api";
import { useWrite } from "@/lib/mutations";
import type { Site } from "@/lib/types";

function NewSite({ onDone }: { onDone: () => void }) {
  const form = useForm({ defaultValues: { code: "", name: "", location: "" } });
  const write = useWrite<Record<string, string>>({ path: "/sites", success: "Site created", onSuccess: onDone });
  const fe = (k: string) => (write.error && isApiError(write.error) ? write.error.fieldErrors[k] : undefined);
  return (
    <form noValidate onSubmit={form.handleSubmit((v) => write.mutate({ ...v, code: v.code.toUpperCase() }))} className="space-y-4">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-[120px_1fr]">
        <Field id="code" label="Code" required hint="2–8 letters or digits" error={fe("code")}>
          <Input id="code" className="uppercase" maxLength={8} {...form.register("code")} />
        </Field>
        <Field id="name" label="Name" required error={fe("name")}>
          <Input id="name" {...form.register("name")} />
        </Field>
      </div>
      <Field id="loc" label="Location">
        <Input id="loc" {...form.register("location")} />
      </Field>
      <InlineError message={write.error && isApiError(write.error) && !Object.keys(write.error.fieldErrors).length ? write.error.message : null} />
      <div className="flex justify-end">
        <Button type="submit" variant="primary" loading={write.isPending}>
          Create site
        </Button>
      </div>
    </form>
  );
}

export default function Sites() {
  const me = useMe();
  const q = useQuery({ queryKey: ["sites"], queryFn: () => api<Site[]>("/sites") });
  const [creating, setCreating] = useState(false);
  const [toggle, setToggle] = useState<Site | null>(null);
  const patch = useWrite<{ id: string; expected_version: number; status: string }>({
    method: "PATCH",
    path: (b) => `/sites/${b.id}`,
    success: (s: unknown) => ((s as Site).status === "archived" ? "Site archived" : "Site reactivated"),
  });

  return (
    <>
      <PageHeader
        title="Sites"
        meta="Archived sites stay visible for history but accept no new records."
        actions={
          me.permissions.manage_sites ? (
            <Button variant="primary" onClick={() => setCreating(true)}>
              <Plus className="size-4" aria-hidden /> New site
            </Button>
          ) : null
        }
      />
      {q.isPending ? <Skeleton rows={4} /> : null}
      {q.isError ? <ErrorState error={q.error} onRetry={() => void q.refetch()} /> : null}
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        {q.data?.map((s) => (
          <Card key={s.id} className="p-4">
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <p className="ref-id text-muted">{s.code}</p>
                <h2 className="text-[15px] font-semibold text-ink">{s.name}</h2>
                <p className="text-xs text-muted">{s.location || "—"}</p>
              </div>
              {s.status === "archived" ? <Badge>Archived</Badge> : <Badge tone="ok">Active</Badge>}
            </div>
            <dl className="mt-3 grid grid-cols-3 gap-2 border-t border-line pt-3 text-center">
              <div>
                <dt className="text-xs text-muted">Open hazards</dt>
                <dd className="font-mono text-lg font-semibold">{s.open_hazards}</dd>
              </div>
              <div>
                <dt className="text-xs text-muted">Open actions</dt>
                <dd className="font-mono text-lg font-semibold">{s.open_actions}</dd>
              </div>
              <div>
                <dt className="text-xs text-muted">People</dt>
                <dd className="font-mono text-lg font-semibold">{s.member_count}</dd>
              </div>
            </dl>
            {me.permissions.manage_sites ? (
              <Button size="sm" className="mt-3" onClick={() => setToggle(s)}>
                {s.status === "archived" ? "Reactivate" : "Archive"}
              </Button>
            ) : null}
          </Card>
        ))}
      </div>
      <Modal open={creating} onOpenChange={setCreating} title="New site">
        {creating ? <NewSite onDone={() => setCreating(false)} /> : null}
      </Modal>
      {toggle ? (
        <ConfirmDialog
          open
          onOpenChange={(o) => !o && setToggle(null)}
          title={toggle.status === "archived" ? `Reactivate ${toggle.name}?` : `Archive ${toggle.name}?`}
          description={toggle.status === "archived" ? "People assigned to it can report again." : "Existing records stay. No new hazards, incidents or inspections can be created for this site."}
          confirmLabel={toggle.status === "archived" ? "Reactivate" : "Archive"}
          tone="dark"
          onConfirm={() => patch.mutateAsync({ id: toggle.id, expected_version: toggle.version, status: toggle.status === "archived" ? "active" : "archived" })}
        />
      ) : null}
    </>
  );
}
