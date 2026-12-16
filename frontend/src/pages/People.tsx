import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { useMe } from "@/app/session";
import { Modal } from "@/components/Dialog";
import { Badge, Button, Card, EmptyState, ErrorState, PageHeader, Skeleton } from "@/components/ui";
import { api } from "@/lib/api";
import { useWrite } from "@/lib/mutations";
import type { Site, User } from "@/lib/types";

function Memberships({ user, sites, onDone }: { user: User; sites: Site[]; onDone: () => void }) {
  const [selected, setSelected] = useState<string[]>(user.site_ids);
  const write = useWrite<{ site_ids: string[] }>({ method: "PATCH", path: `/users/${user.id}`, success: "Site access updated", onSuccess: onDone });
  return (
    <div className="space-y-3">
      <fieldset className="space-y-2">
        <legend className="mb-1 text-[13px] font-medium text-ink">Sites {user.display_name} can access</legend>
        {sites.map((s) => (
          <label key={s.id} className="flex items-center gap-2 text-[13px] text-ink">
            <input
              type="checkbox"
              className="size-4 accent-navy-900"
              checked={selected.includes(s.id)}
              onChange={(e) => setSelected((cur) => (e.target.checked ? [...cur, s.id] : cur.filter((x) => x !== s.id)))}
            />
            <span className="ref-id text-muted">{s.code}</span> {s.name}
            {s.status === "archived" ? <span className="text-xs text-muted">(archived)</span> : null}
          </label>
        ))}
      </fieldset>
      <div className="flex justify-end gap-2">
        <Button onClick={onDone}>Cancel</Button>
        <Button variant="primary" loading={write.isPending} onClick={() => write.mutate({ site_ids: selected })}>
          Save
        </Button>
      </div>
    </div>
  );
}

export default function People() {
  const me = useMe();
  const users = useQuery({ queryKey: ["users"], queryFn: () => api<User[]>("/users") });
  const sites = useQuery({ queryKey: ["sites"], queryFn: () => api<Site[]>("/sites") });
  const [editing, setEditing] = useState<User | null>(null);
  const toggle = useWrite<{ id: string; active: boolean }>({ method: "PATCH", path: (b) => `/users/${b.id}`, success: "Account updated" });
  const siteCode = (id: string) => sites.data?.find((s) => s.id === id)?.code ?? "";

  if (!me.permissions.manage_users) return <EmptyState title="Only administrators manage people" />;

  return (
    <>
      <PageHeader title="People" meta="Fictional demo accounts. Roles are fixed; site access can change." />
      <Card>
        {users.isPending ? <Skeleton rows={8} /> : null}
        {users.isError ? <ErrorState error={users.error} onRetry={() => void users.refetch()} /> : null}
        <ul className="divide-y divide-line">
          {users.data?.map((u) => (
            <li key={u.id} className="flex flex-col gap-2 px-4 py-3 sm:flex-row sm:items-center">
              <div className="min-w-0 flex-1">
                <p className="text-[14px] font-medium text-ink">
                  {u.display_name} {!u.active ? <Badge>Inactive</Badge> : null}
                </p>
                <p className="text-xs text-muted">
                  {u.role_label} · {u.job_title}
                </p>
              </div>
              <p className="ref-id text-xs text-muted sm:w-40">{u.role === "admin" ? "All sites" : u.site_ids.map(siteCode).join(" · ") || "No sites"}</p>
              {u.role !== "admin" ? (
                <div className="flex gap-2">
                  <Button size="sm" onClick={() => setEditing(u)}>
                    Sites
                  </Button>
                  <Button size="sm" variant="ghost" onClick={() => toggle.mutate({ id: u.id, active: !u.active })}>
                    {u.active ? "Deactivate" : "Activate"}
                  </Button>
                </div>
              ) : null}
            </li>
          ))}
        </ul>
      </Card>
      <Modal open={editing !== null} onOpenChange={(o) => !o && setEditing(null)} title="Site access">
        {editing && sites.data ? <Memberships user={editing} sites={sites.data} onDone={() => setEditing(null)} /> : null}
      </Modal>
    </>
  );
}
