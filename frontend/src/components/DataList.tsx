import clsx from "clsx";
import { ChevronLeft, ChevronRight } from "lucide-react";
import type { ReactNode } from "react";
import { useNavigate } from "react-router";

import { Button } from "@/components/ui";

export type Column<T> = {
  key: string;
  header: string;
  cell: (row: T) => ReactNode;
  className?: string;
  /** Hidden on tablet widths to keep tables readable. */
  wide?: boolean;
};

/**
 * Dense table on desktop, compact cards on phones. Rows link to a detail page;
 * the first column holds the real link so keyboard and screen reader users get one tab stop per row.
 */
export function DataList<T extends { id: string }>({
  rows,
  columns,
  href,
  card,
  caption,
}: {
  rows: T[];
  columns: Column<T>[];
  href: (row: T) => string;
  card: (row: T) => ReactNode;
  caption: string;
}) {
  const navigate = useNavigate();
  return (
    <>
      <table className="hidden w-full text-left text-[13px] md:table">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr className="border-b border-line text-xs text-muted">
            {columns.map((c) => (
              <th key={c.key} scope="col" className={clsx("px-3 py-2 font-medium first:pl-4 last:pr-4", c.wide && "hidden xl:table-cell", c.className)}>
                {c.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr
              key={row.id}
              onClick={(e) => {
                if ((e.target as HTMLElement).closest("a,button")) return;
                navigate(href(row));
              }}
              className="cursor-pointer border-b border-line last:border-0 hover:bg-hover"
            >
              {columns.map((c) => (
                <td key={c.key} className={clsx("px-3 py-2.5 align-middle first:pl-4 last:pr-4", c.wide && "hidden xl:table-cell", c.className)}>
                  {c.cell(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <ul className="divide-y divide-line md:hidden" aria-label={caption}>
        {rows.map((row) => (
          <li key={row.id}>{card(row)}</li>
        ))}
      </ul>
    </>
  );
}

export function Pagination({ page, pageSize, total, onPage }: { page: number; pageSize: number; total: number; onPage: (page: number) => void }) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  if (total === 0) return null;
  const from = (page - 1) * pageSize + 1;
  const to = Math.min(total, page * pageSize);
  return (
    <nav aria-label="Pagination" className="flex items-center justify-between border-t border-line px-4 py-2.5 text-[13px] text-muted">
      <span>
        {from}–{to} of {total}
      </span>
      <div className="flex gap-1">
        <Button size="sm" variant="ghost" disabled={page <= 1} onClick={() => onPage(page - 1)} aria-label="Previous page">
          <ChevronLeft className="size-4" aria-hidden />
        </Button>
        <Button size="sm" variant="ghost" disabled={page >= pages} onClick={() => onPage(page + 1)} aria-label="Next page">
          <ChevronRight className="size-4" aria-hidden />
        </Button>
      </div>
    </nav>
  );
}
