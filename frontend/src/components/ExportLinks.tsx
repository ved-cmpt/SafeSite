import { Download } from "lucide-react";

import { buttonClass } from "@/components/ui";

/**
 * Downloads of the analysis workbook and the two-page report for one explicit source.
 * `query` is a ready-made query string (empty values are meaningful, e.g. `categories=`).
 */
export function ExportLinks({ query, label = "Download" }: { query: string; label?: string }) {
  const files = [
    { href: `/api/v1/exports/analysis-workbook?${query}`, text: "Excel workbook", short: "Excel" },
    { href: `/api/v1/exports/findings-report?${query}&format=docx`, text: "Word report", short: "Word" },
    { href: `/api/v1/exports/findings-report?${query}&format=pdf`, text: "PDF report", short: "PDF" },
  ];
  return (
    <div role="group" aria-label={label} className="flex flex-wrap items-center gap-1.5">
      {files.map((f) => (
        <a key={f.short} href={f.href} download className={buttonClass("secondary", "sm")} aria-label={`${label}: ${f.text}`} title={f.text}>
          <Download className="size-3.5" aria-hidden /> {f.short}
        </a>
      ))}
    </div>
  );
}
