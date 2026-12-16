import { useQuery } from "@tanstack/react-query";
import clsx from "clsx";
import { useNavigate } from "react-router";

import { Badge, Button, Card, EmptyState, ErrorState, PageHeader, Skeleton } from "@/components/ui";
import { Pagination } from "@/components/DataList";
import { Segments, useListState } from "@/features/shared/listing";
import { api } from "@/lib/api";
import { relativeTime, formatDateTime } from "@/lib/format";
import { NOTIFICATION_TYPES, label } from "@/lib/labels";
import { useWrite } from "@/lib/mutations";
import type { Notification, Page } from "@/lib/types";

const PATHS: Record<string, string> = { hazard: "/app/hazards/", incident: "/app/incidents/", action: "/app/actions/", inspection: "/app/inspections/" };

export default function Notifications() {
  const navigate = useNavigate();
  const list = useListState({ unread: "" });
  const unread = list.get("unread") === "true";
  const q = useQuery({ queryKey: ["notifications", unread, list.page], queryFn: () => api<Page<Notification>>("/notifications", { query: { unread, page: list.page } }) });
  const readAll = useWrite<undefined>({ path: "/notifications/read-all", success: "All marked as read" });
  const read = useWrite<string>({ path: (id) => `/notifications/${id}/read`, quietErrors: true });

  return (
    <>
      <PageHeader
        title="Inbox"
        meta="Assignments, reviews and reminders. In-app only; no email is sent."
        actions={
          <Button onClick={() => readAll.mutate(undefined)} loading={readAll.isPending}>
            Mark all read
          </Button>
        }
      />
      <Card>
        <div className="border-b border-line p-3">
          <Segments
            label="Filter"
            value={unread ? "true" : ""}
            onChange={(v) => list.set({ unread: v })}
            options={[
              ["", "All"],
              ["true", "Unread"],
            ]}
          />
        </div>
        {q.isPending ? <Skeleton rows={6} /> : null}
        {q.isError ? <ErrorState error={q.error} onRetry={() => void q.refetch()} /> : null}
        {q.data?.items.length === 0 ? <EmptyState title={unread ? "You're all caught up" : "No notifications yet"} /> : null}
        <ul className="divide-y divide-line">
          {q.data?.items.map((n) => (
            <li key={n.id}>
              <button
                type="button"
                onClick={() => {
                  if (!n.read_at) read.mutate(n.id);
                  navigate((PATHS[n.resource_type] ?? "/app/") + n.resource_id);
                }}
                className={clsx("flex w-full items-start gap-3 px-4 py-3 text-left hover:bg-hover", !n.read_at && "bg-signal-soft/50")}
              >
                <span aria-hidden className={clsx("mt-1.5 size-2 shrink-0 rounded-full", n.read_at ? "bg-transparent" : "bg-navy-900")} />
                <span className="min-w-0 flex-1">
                  <span className="flex flex-wrap items-center gap-2">
                    <Badge tone={n.priority === "high" ? "danger" : "neutral"}>{label(NOTIFICATION_TYPES, n.type)}</Badge>
                    {!n.read_at ? <span className="sr-only">Unread.</span> : null}
                    <span className={clsx("text-[13.5px]", n.read_at ? "text-ink" : "font-semibold text-ink")}>{n.title}</span>
                  </span>
                  <time dateTime={n.created_at} title={formatDateTime(n.created_at)} className="mt-0.5 block text-xs text-muted">
                    {relativeTime(n.created_at)}
                  </time>
                </span>
              </button>
            </li>
          ))}
        </ul>
        {q.data ? <Pagination page={q.data.page} pageSize={q.data.page_size} total={q.data.total} onPage={(p) => list.set({ page: String(p) })} /> : null}
      </Card>
    </>
  );
}
