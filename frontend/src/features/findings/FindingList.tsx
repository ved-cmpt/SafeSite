import { useQuery } from "@tanstack/react-query";
import { BookmarkPlus, LineChart } from "lucide-react";
import { Link, useNavigate } from "react-router";

import { useMe } from "@/app/session";
import { DataList } from "@/components/DataList";
import { Badge, Button, Card, EmptyState, ErrorState, LinkButton, PageHeader, RefId, Skeleton } from "@/components/ui";
import { shareText } from "@/features/findings/links";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { useWrite } from "@/lib/mutations";
import type { Finding, FindingDetail } from "@/lib/types";

export function SourceBadge({ f }: { f: Pick<Finding, "source_type"> }) {
  return f.source_type === "research" ? <Badge tone="info">Public research</Badge> : <Badge tone="neutral">Demo records</Badge>;
}

export function StaleBadge({ f }: { f: Pick<Finding, "source_changed" | "is_latest"> }) {
  if (!f.is_latest) return <Badge tone="neutral">Superseded</Badge>;
  return f.source_changed ? <Badge tone="warn">Source changed</Badge> : null;
}

export default function FindingList() {
  const me = useMe();
  const navigate = useNavigate();
  const q = useQuery({ queryKey: ["findings"], queryFn: () => api<Finding[]>("/findings") });
  const saveOperational = useWrite<{ source_type: "operational" }, FindingDetail>({
    path: "/findings",
    success: (f) => `Saved ${f.reference} as a proposed review`,
    onSuccess: (f) => navigate(`/app/findings/${f.id}`),
  });

  return (
    <>
      <PageHeader
        title="Findings"
        meta={q.data ? `${q.data.length} saved · proposed reviews, not records` : " "}
        actions={
          <>
            <LinkButton to="/app/research" variant="secondary">
              <LineChart className="size-4" aria-hidden /> Research
            </LinkButton>
            {me.permissions.save_findings ? (
              <Button variant="primary" loading={saveOperational.isPending} onClick={() => saveOperational.mutate({ source_type: "operational" })}>
                <BookmarkPlus className="size-4" aria-hidden /> Save from demo records
              </Button>
            ) : null}
          </>
        }
      />
      <Card>
        {q.isPending ? <Skeleton rows={6} /> : null}
        {q.isError ? <ErrorState error={q.error} onRetry={() => void q.refetch()} /> : null}
        {q.data && q.data.length === 0 ? (
          <EmptyState title="No findings saved yet" action={<LinkButton to="/app/research">Open Research</LinkButton>}>
            A finding keeps a question, its numbers, filters and source version together, so it can be reopened and checked later.
          </EmptyState>
        ) : null}
        {q.data && q.data.length > 0 ? (
          <DataList
            caption="Findings"
            rows={q.data}
            href={(f) => `/app/findings/${f.id}`}
            columns={[
              { key: "ref", header: "Ref", className: "w-[110px]", cell: (f) => <Link to={`/app/findings/${f.id}`} className="ref-id font-semibold text-ink hover:underline">{f.reference}</Link> },
              { key: "title", header: "Finding", cell: (f) => <span className="line-clamp-2 text-ink">{f.title}</span> },
              { key: "source", header: "Source", className: "w-[150px]", cell: (f) => <SourceBadge f={f} /> },
              { key: "share", header: "Measure", wide: true, className: "w-[190px]", cell: (f) => <span className="font-mono text-[13px] text-ink">{shareText(f)}</span> },
              { key: "v", header: "Version", className: "w-[130px]", cell: (f) => <span className="inline-flex items-center gap-1.5 text-muted">v{f.version} <StaleBadge f={f} /></span> },
              { key: "date", header: "Saved", className: "w-[110px]", cell: (f) => <span className="text-muted">{formatDate(f.created_at)}</span> },
            ]}
            card={(f) => (
              <Link to={`/app/findings/${f.id}`} className="block px-4 py-3 active:bg-hover">
                <div className="flex items-center justify-between gap-2">
                  <RefId>{f.reference}</RefId>
                  <span className="inline-flex gap-1.5">
                    <SourceBadge f={f} />
                    <StaleBadge f={f} />
                  </span>
                </div>
                <p className="mt-1 text-[14px] font-medium text-ink">{f.title}</p>
                <p className="mt-1 font-mono text-xs text-muted">
                  {shareText(f)} · v{f.version}
                </p>
              </Link>
            )}
          />
        ) : null}
      </Card>
    </>
  );
}
