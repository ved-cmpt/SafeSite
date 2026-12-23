import type { Finding } from "@/lib/types";

/** The view a finding was computed from, with the same filters, so its evidence can be reopened. */
export function evidenceLink(f: Pick<Finding, "source_type" | "filters"> & { snapshot?: Record<string, unknown> }): string {
  const q = new URLSearchParams();
  const filters = f.filters;
  if (f.source_type === "research") {
    if (typeof filters.dataset === "string") q.set("dataset", filters.dataset);
    if (Array.isArray(filters.periods)) q.set("periods", filters.periods.join(","));
    if (Array.isArray(filters.categories)) q.set("categories", filters.categories.join(","));
    return `/app/research?${q.toString()}`;
  }
  q.set("status", "reported");
  if (typeof filters.from === "string") q.set("from", filters.from);
  if (typeof filters.to === "string") q.set("to", filters.to);
  const totals = f.snapshot?.category_totals;
  const top = Array.isArray(totals) ? (totals[0] as { category?: string } | undefined) : undefined;
  if (top?.category) q.set("category", top.category);
  return `/app/hazards?${q.toString()}`;
}

export function shareText(f: Pick<Finding, "numerator" | "denominator" | "share">): string {
  if (f.numerator === null || f.denominator === null) return "Unavailable";
  if (f.denominator === 0) return "Unavailable (no records in scope)";
  return `${f.numerator} of ${f.denominator} (${f.share ?? "—"}%)`;
}
