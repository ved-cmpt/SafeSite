import { useQuery } from "@tanstack/react-query";
import { FileText, History as HistoryIcon } from "lucide-react";

import { Card, CardHeader, ErrorState, Skeleton } from "@/components/ui";
import { api } from "@/lib/api";
import { bytes, formatDateTime } from "@/lib/format";
import { AUDIT_ACTIONS, STATUS_LABELS, label } from "@/lib/labels";
import type { AuditEvent, Evidence } from "@/lib/types";

function describeChange(before: Record<string, unknown> | null, after: Record<string, unknown> | null): string {
  if (!after) return "";
  const parts: string[] = [];
  for (const [key, value] of Object.entries(after)) {
    const old = before?.[key];
    if (key === "status") {
      parts.push(`${label(STATUS_LABELS, String(old ?? "")) || "—"} → ${label(STATUS_LABELS, String(value))}`);
    } else if (typeof value === "string" || typeof value === "number") {
      const text = String(value);
      parts.push(`${key.replace(/_/g, " ")}: ${text.length > 60 ? `${text.slice(0, 60)}…` : text}`);
    }
  }
  return parts.slice(0, 3).join(" · ");
}

export function AuditTimeline({ type, id }: { type: string; id: string }) {
  const q = useQuery({ queryKey: ["audit", type, id], queryFn: () => api<AuditEvent[]>(`/audit/${type}/${id}`) });
  return (
    <Card aria-labelledby="history-title">
      <CardHeader id="history-title" title={<span className="inline-flex items-center gap-2"><HistoryIcon className="size-4 text-muted" aria-hidden /> History</span>} />
      {q.isPending ? <Skeleton rows={3} /> : null}
      {q.isError ? <ErrorState error={q.error} onRetry={() => void q.refetch()} /> : null}
      {q.data ? (
        <ol className="relative px-4 py-3" aria-label="Audit history, oldest first">
          {q.data.map((e, i) => (
            <li key={e.id} className="relative flex gap-3 pb-4 last:pb-0">
              {i < q.data.length - 1 ? <span aria-hidden className="absolute top-3 bottom-0 left-[5px] w-px bg-line" /> : null}
              <span aria-hidden className="relative mt-1.5 size-[11px] shrink-0 rounded-full border-2 border-navy-600 bg-surface" />
              <div className="min-w-0">
                <p className="text-[13px] text-ink">
                  <span className="font-medium">{type === "action" && e.action === "created" ? "Assigned" : label(AUDIT_ACTIONS, e.action)}</span> <span className="text-muted">by {e.actor}</span>
                </p>
                {describeChange(e.before, e.after) ? <p className="text-xs text-muted">{describeChange(e.before, e.after)}</p> : null}
                {e.reason ? <p className="mt-0.5 text-xs text-ink">“{e.reason}”</p> : null}
                <p className="mt-0.5 text-[11.5px] text-subtle">
                  <time dateTime={e.created_at}>{formatDateTime(e.created_at)}</time>
                </p>
              </div>
            </li>
          ))}
        </ol>
      ) : null}
    </Card>
  );
}

export function useEvidence() {
  return useQuery({ queryKey: ["evidence"], queryFn: () => api<Evidence[]>("/evidence"), staleTime: 60_000 });
}

export function EvidenceList({ parentId }: { parentId: string }) {
  const q = useEvidence();
  const items = (q.data ?? []).filter((e) => e.parent_id === parentId);
  if (!q.data || items.length === 0) return null;
  return (
    <Card aria-labelledby="evidence-title">
      <CardHeader id="evidence-title" title="Evidence" />
      <ul className="divide-y divide-line">
        {items.map((e) => (
          <li key={e.id} className="flex items-center gap-3 px-4 py-2.5">
            <FileText className="size-4 shrink-0 text-muted" aria-hidden />
            <div className="min-w-0 flex-1">
              <p className="truncate text-[13px] text-ink">{e.caption}</p>
              <p className="text-xs text-muted">
                {e.media_type} · {bytes(e.size_bytes)} · {e.uploaded_by}
              </p>
            </div>
          </li>
        ))}
      </ul>
      <p className="border-t border-line px-4 py-2 text-[11.5px] text-muted">Metadata only. The demo stores no files.</p>
    </Card>
  );
}
