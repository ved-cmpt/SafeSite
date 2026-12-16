import { FileText, Printer } from "lucide-react";
import { Link } from "react-router";

import { Card, EmptyState, ErrorState, PageHeader, Skeleton } from "@/components/ui";
import { useEvidence } from "@/features/shared/History";
import { bytes, formatDate } from "@/lib/format";

const PATHS = { hazard: "/app/hazards/", incident: "/app/incidents/", action: "/app/actions/" } as const;

export default function Documents() {
  const q = useEvidence();
  return (
    <>
      <PageHeader title="Documents" meta="Evidence metadata attached to records, and printable record summaries. The demo stores no files." />
      <Card>
        {q.isPending ? <Skeleton rows={6} /> : null}
        {q.isError ? <ErrorState error={q.error} onRetry={() => void q.refetch()} /> : null}
        {q.data?.length === 0 ? <EmptyState title="No evidence on records you can see" /> : null}
        {q.data && q.data.length > 0 ? (
          <table className="w-full text-left text-[13px]">
            <caption className="sr-only">Evidence</caption>
            <thead>
              <tr className="border-b border-line text-xs text-muted">
                <th scope="col" className="px-4 py-2 font-medium">File</th>
                <th scope="col" className="hidden px-3 py-2 font-medium md:table-cell">Type</th>
                <th scope="col" className="px-3 py-2 font-medium">Record</th>
                <th scope="col" className="hidden px-3 py-2 font-medium sm:table-cell">Added</th>
                <th scope="col" className="px-4 py-2 text-right font-medium">
                  <span className="sr-only">Print</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {q.data.map((e) => (
                <tr key={e.id} className="border-b border-line last:border-0">
                  <td className="px-4 py-2.5">
                    <span className="flex items-center gap-2">
                      <FileText className="size-4 shrink-0 text-muted" aria-hidden />
                      <span className="min-w-0">
                        <span className="block truncate text-ink">{e.caption}</span>
                        <span className="block text-xs text-muted">
                          {bytes(e.size_bytes)} · {e.uploaded_by}
                        </span>
                      </span>
                    </span>
                  </td>
                  <td className="hidden px-3 py-2.5 text-muted md:table-cell">{e.media_type}</td>
                  <td className="px-3 py-2.5">
                    <Link to={PATHS[e.parent_type] + e.parent_id} className="ref-id text-link hover:underline">
                      {e.parent_reference}
                    </Link>
                  </td>
                  <td className="hidden px-3 py-2.5 text-muted sm:table-cell">{formatDate(e.created_at)}</td>
                  <td className="px-4 py-2.5 text-right">
                    {e.parent_type !== "action" ? (
                      <Link to={`/print/${e.parent_type}/${e.parent_id}`} className="inline-flex rounded p-1.5 text-muted hover:bg-hover hover:text-ink" aria-label={`Print ${e.parent_reference}`}>
                        <Printer className="size-4" aria-hidden />
                      </Link>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : null}
      </Card>
    </>
  );
}
