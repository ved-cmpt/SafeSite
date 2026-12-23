import { keepPreviousData, useQuery } from "@tanstack/react-query";
import clsx from "clsx";
import { BookmarkPlus, ExternalLink, FileCheck2, Info } from "lucide-react";
import { useMemo, useState, type ReactNode } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { Bar, BarChart, CartesianGrid, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { useMe } from "@/app/session";
import { AXIS, ChartCard, ChartTooltip, SERIES } from "@/components/ChartCard";
import { ExportLinks } from "@/components/ExportLinks";
import { Badge, Button, Card, CardHeader, ErrorState, Field, PageHeader, Select, Skeleton } from "@/components/ui";
import { Notice } from "@/features/shared/RecordLayout";
import { Segments } from "@/features/shared/listing";
import { api } from "@/lib/api";
import { useWrite } from "@/lib/mutations";
import type { FindingDetail, ResearchDataset, ResearchSummary } from "@/lib/types";

const fmt = new Intl.NumberFormat("en-CA");

function csv(value: string | null): string[] | null {
  return value === null ? null : value.split(",").filter(Boolean);
}

/** Selection lives in the URL so a saved finding can reopen exactly the same view. */
function useSelection(datasets: ResearchDataset[] | undefined) {
  const [params, setParams] = useSearchParams();
  const dataset = datasets?.find((d) => d.key === params.get("dataset")) ?? datasets?.[0];
  const periods = csv(params.get("periods"));
  const categories = csv(params.get("categories"));
  const update = (patch: Record<string, string | null>) => {
    const next = new URLSearchParams(params);
    for (const [k, v] of Object.entries(patch)) {
      if (v === null) next.delete(k);
      else next.set(k, v);
    }
    setParams(next, { replace: true });
  };
  return { dataset, periods, categories, update, params };
}

function Stat({ label, value, tone }: { label: string; value: ReactNode; tone?: "warn" }) {
  return (
    <div className="rounded-md border border-line px-3 py-2">
      <p className="text-xs text-muted">{label}</p>
      <p className={clsx("font-mono text-lg font-semibold", tone === "warn" ? "text-warn" : "text-ink")}>{value}</p>
    </div>
  );
}

function CheckGroup({ legend, options, selected, onChange }: { legend: string; options: [string, string][]; selected: string[]; onChange: (v: string[]) => void }) {
  return (
    <fieldset className="min-w-0">
      <legend className="mb-1.5 text-[13px] font-medium text-ink">{legend}</legend>
      <div className="flex flex-wrap gap-1.5">
        {options.map(([value, text]) => {
          const on = selected.includes(value);
          return (
            <label
              key={value}
              className={clsx(
                "inline-flex h-8 cursor-pointer items-center gap-1.5 rounded-md border px-2.5 text-[13px] focus-within:ring-2 focus-within:ring-focus",
                on ? "border-navy-700 bg-navy-50 text-ink" : "border-line text-muted hover:border-line-strong",
              )}
            >
              <input
                type="checkbox"
                className="size-3.5 accent-navy-800"
                checked={on}
                onChange={() => onChange(on ? selected.filter((s) => s !== value) : [...selected, value])}
              />
              {text}
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}

function SourcePanel({ ds }: { ds: ResearchDataset }) {
  return (
    <Card aria-labelledby="source-title">
      <CardHeader id="source-title" title="Source" actions={<Badge tone={ds.classification === "public" ? "info" : "warn"}>{ds.classification === "public" ? "Public data" : "Synthetic fixture"}</Badge>} />
      <div className="space-y-3 px-4 pb-4 text-[13px]">
        <dl className="grid grid-cols-[110px_1fr] gap-x-3 gap-y-1.5">
          <dt className="text-muted">Publisher</dt>
          <dd className="text-ink">{ds.publisher}</dd>
          <dt className="text-muted">Geography</dt>
          <dd className="text-ink">{ds.geography}</dd>
          <dt className="text-muted">Industry</dt>
          <dd className="text-ink">{ds.industry}</dd>
          <dt className="text-muted">Unit</dt>
          <dd className="text-ink">{ds.unit}</dd>
          <dt className="text-muted">Retrieved</dt>
          <dd className="text-ink">{ds.retrieved}</dd>
          <dt className="text-muted">Version</dt>
          <dd className="font-mono text-xs break-all text-ink">{ds.version}</dd>
        </dl>
        <div>
          <p className="mb-1 font-medium text-ink">Files</p>
          <ul className="space-y-1.5">
            {ds.source_files.map((f) => (
              <li key={f.file_url}>
                <a href={f.landing_url} target="_blank" rel="noopener noreferrer" className="inline-flex items-start gap-1 text-link underline-offset-2 hover:underline">
                  {f.title}
                  <ExternalLink className="mt-0.5 size-3 shrink-0" aria-hidden />
                  <span className="sr-only">(opens in a new tab)</span>
                </a>
                <span className="block text-xs text-muted">
                  {f.tables} · catalogue date {f.catalogue_date_modified}
                </span>
              </li>
            ))}
          </ul>
        </div>
        <p className="text-xs text-muted">
          <span className="font-medium text-ink">Included:</span> {ds.inclusion_criteria}
        </p>
        <div>
          <p className="mb-1 font-medium text-ink">Limits</p>
          <ul className="list-disc space-y-1 pl-4 text-xs text-muted">
            {ds.limits.map((l) => (
              <li key={l}>{l}</li>
            ))}
          </ul>
        </div>
        <p className="rounded-md bg-canvas px-3 py-2 text-xs text-muted">
          {ds.licence.attribution}{" "}
          <a href={ds.licence.url} target="_blank" rel="noopener noreferrer" className="text-link underline underline-offset-2">
            {ds.licence.name}
            <span className="sr-only"> (opens in a new tab)</span>
          </a>
          . No endorsement by the publisher is implied.
        </p>
      </div>
    </Card>
  );
}

function QualityPanel({ ds }: { ds: ResearchDataset }) {
  const q = ds.quality;
  return (
    <Card aria-labelledby="quality-title">
      <CardHeader id="quality-title" title="Data quality" />
      <div className="space-y-3 px-4 pb-4 text-[13px]">
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
          <Stat label="Rows in snapshot" value={q.raw_rows} />
          <Stat label="Rows counted" value={q.retained_rows} />
          <Stat label="Totals and subtotals" value={q.subtotal_rows} />
          <Stat label="Suppressed cells" value={q.suppressed_cells} tone={q.suppressed_cells ? "warn" : undefined} />
          <Stat label="Duplicate keys" value={q.duplicate_keys} tone={q.duplicate_keys ? "warn" : undefined} />
          <Stat label="Periods" value={ds.periods.length} />
        </div>
        <table className="w-full text-left text-[13px]">
          <caption className="mb-1 text-left text-xs text-muted">Counted categories against the published total for each period</caption>
          <thead>
            <tr className="border-b border-line text-xs text-muted">
              <th scope="col" className="py-1.5 font-medium">Period</th>
              <th scope="col" className="py-1.5 text-right font-medium">Sum of categories</th>
              <th scope="col" className="py-1.5 text-right font-medium">Published total</th>
              <th scope="col" className="py-1.5 pl-3 font-medium">Check</th>
            </tr>
          </thead>
          <tbody>
            {q.reconciliation.map((r) => (
              <tr key={r.period} className="border-b border-line last:border-0">
                <th scope="row" className="py-1.5 font-mono font-normal">{r.period}</th>
                <td className="py-1.5 text-right font-mono">{r.components_known}</td>
                <td className="py-1.5 text-right font-mono">{r.published_total ?? "—"}</td>
                <td className={clsx("py-1.5 pl-3", r.status === "matches" ? "text-ok" : "text-warn")}>
                  {r.status === "matches" ? "Matches" : r.status === "incomplete" ? "Unknown (suppressed)" : r.status === "no_total" ? "No total published" : `Differs by ${r.difference}`}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <details className="text-xs text-muted">
          <summary className="cursor-pointer text-[13px] text-ink">Exclusion log ({q.excluded.length})</summary>
          <ul className="mt-1.5 space-y-0.5">
            {q.excluded.map((e) => (
              <li key={e.line}>
                <span className="font-mono">line {e.line}</span> · {e.period} · {e.category_code}: {e.reason}
              </li>
            ))}
          </ul>
        </details>
      </div>
    </Card>
  );
}

export default function Research() {
  const me = useMe();
  const navigate = useNavigate();
  const datasets = useQuery({ queryKey: ["research", "datasets"], queryFn: () => api<ResearchDataset[]>("/research/datasets"), staleTime: Infinity });
  const sel = useSelection(datasets.data);
  const ds = sel.dataset;
  // Built by hand: an explicitly empty selection (`categories=`) must reach the server as such.
  const query = useMemo(() => {
    const q = new URLSearchParams();
    if (ds) q.set("dataset", ds.key);
    if (sel.periods) q.set("periods", sel.periods.join(","));
    if (sel.categories) q.set("categories", sel.categories.join(","));
    return q.toString();
  }, [ds, sel.periods, sel.categories]);
  const summary = useQuery({
    queryKey: ["research", "summary", query],
    queryFn: () => api<ResearchSummary>(`/research/summary?${query}`),
    enabled: Boolean(ds),
    placeholderData: keepPreviousData,
  });
  const [focus, setFocus] = useState<string | null>(null);
  const save = useWrite<Record<string, unknown>, FindingDetail>({
    path: "/findings",
    success: (f) => `Saved ${f.reference} as a proposed review`,
    onSuccess: (f) => navigate(`/app/findings/${f.id}`),
  });

  if (datasets.isPending) return <Skeleton rows={10} />;
  if (datasets.isError) return <ErrorState error={datasets.error} onRetry={() => void datasets.refetch()} />;
  if (!ds) return null;

  const s = summary.data;
  const series = ds.series;
  const currentSeries = s?.series ?? series[series.length - 1];
  const chosenPeriods = s?.selection.periods ?? [];
  const chosenCategories = s?.selection.categories ?? [];
  const bars = (s?.categories ?? []).map((c) => ({ code: c.code, name: c.label, count: c.count ?? 0, share: c.share, label: c.count === null ? "unknown" : `${fmt.format(c.count)} (${c.share ?? "—"}%)` }));
  const rows = s ? s.rows.filter((r) => !focus || r.category === focus) : [];
  const tick = { fill: AXIS.tick, fontSize: 11 };
  const span = chosenPeriods.length ? (chosenPeriods.length > 1 ? `${chosenPeriods[0]}–${chosenPeriods[chosenPeriods.length - 1]}` : chosenPeriods[0]) : "no period";

  return (
    <>
      <PageHeader
        title="Research"
        meta="Public statistics, kept apart from your demo workspace"
        actions={
          <>
            {me.permissions.export ? <ExportLinks query={`source=research&${query}`} label="Download this selection" /> : null}
            <Link to="/app/findings" className="inline-flex h-9 items-center gap-1.5 rounded-md px-2 text-[13px] font-medium text-link hover:underline">
              <FileCheck2 className="size-4" aria-hidden /> Saved findings
            </Link>
          </>
        }
      />
      <Notice tone="info">
        <Info className="mr-1 inline size-4 align-[-3px]" aria-hidden />
        These are published aggregate counts for {ds.geography}. They are never added to your workspace&rsquo;s records or overview, and they are counts, not rates.
      </Notice>

      <Card className="mb-4 space-y-3 p-3">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-[minmax(0,320px)_1fr] md:items-end">
          <Field id="r-dataset" label="Dataset" required>
            <Select id="r-dataset" value={ds.key} onChange={(e) => { setFocus(null); sel.update({ dataset: e.target.value, periods: null, categories: null }); }}>
              {(datasets.data ?? []).map((d) => (
                <option key={d.key} value={d.key}>
                  {d.title}
                </option>
              ))}
            </Select>
          </Field>
          {series.length > 1 ? (
            <div>
              <p className="mb-1.5 text-[13px] font-medium text-ink">Series</p>
              <div className="overflow-x-auto">
                <Segments
                  label="Series"
                  value={currentSeries?.id ?? ""}
                  onChange={(id) => {
                    const target = series.find((x) => x.id === id);
                    if (target) sel.update({ periods: target.periods.join(",") });
                  }}
                  options={series.map((x) => [x.id, x.label] as [string, string])}
                />
              </div>
            </div>
          ) : null}
        </div>
        {currentSeries ? <p className="text-xs text-muted">{currentSeries.basis}</p> : null}
        <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
          <CheckGroup
            legend="Periods"
            options={(currentSeries?.periods ?? ds.periods).map((p) => [p, p])}
            selected={chosenPeriods}
            onChange={(v) => sel.update({ periods: (currentSeries?.periods ?? ds.periods).filter((p) => v.includes(p)).join(",") })}
          />
          <CheckGroup
            legend={ds.dimension}
            options={ds.categories.map((c) => [c.code, c.label])}
            selected={chosenCategories}
            onChange={(v) => {
              setFocus(null);
              sel.update({ categories: ds.categories.map((c) => c.code).filter((c) => v.includes(c)).join(",") });
            }}
          />
        </div>
      </Card>

      {summary.isError ? <ErrorState error={summary.error} onRetry={() => void summary.refetch()} /> : null}
      {!s ? <Skeleton rows={8} /> : null}
      {s ? (
        <div className={clsx("grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1fr)_380px]", summary.isPlaceholderData && "opacity-70")}>
          <div className="min-w-0 space-y-4">
            <Card aria-labelledby="answer-title">
              <CardHeader
                id="answer-title"
                title="Which category merits a closer review?"
                actions={
                  me.permissions.save_findings && s.answer.status === "supported" ? (
                    <Button size="sm" variant="dark" loading={save.isPending} onClick={() => save.mutate({ source_type: "research", dataset: ds.key, periods: s.selection.periods, categories: s.selection.categories })}>
                      <BookmarkPlus className="size-4" aria-hidden /> Save as finding
                    </Button>
                  ) : null
                }
              />
              <div className="space-y-3 px-4 pb-4 text-[13px]" aria-live="polite">
                <p className="text-[15px] font-semibold text-ink" data-testid="research-headline">{s.answer.headline}</p>
                {s.answer.evidence.length ? (
                  <ul className="list-disc space-y-1 pl-4 text-ink">
                    {s.answer.evidence.map((e) => (
                      <li key={e}>{e}</li>
                    ))}
                  </ul>
                ) : null}
                <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                  <div>
                    <p className="mb-1 font-medium text-ink">What could change this</p>
                    <ul className="list-disc space-y-1 pl-4 text-muted">
                      {s.answer.uncertainty.map((u) => (
                        <li key={u}>{u}</li>
                      ))}
                    </ul>
                  </div>
                  <div>
                    <p className="mb-1 font-medium text-ink">Next data checks</p>
                    <ol className="list-decimal space-y-1 pl-4 text-muted">
                      {s.answer.next_checks.map((n) => (
                        <li key={n}>{n}</li>
                      ))}
                    </ol>
                  </div>
                </div>
                {s.answer.caution ? <p className="text-xs text-muted">{s.answer.caution}</p> : null}
              </div>
            </Card>

            <ChartCard
              title={`${ds.unit} by ${ds.dimension.toLowerCase()}`}
              subtitle={`${span} · ${fmt.format(s.observations)} recorded${s.unknown_cells ? ` · ${s.unknown_cells} cell(s) unknown` : ""} · shares of ${fmt.format(s.observations)}`}
              table={{
                columns: [ds.dimension, "Count", "Share (%)", "Denominator"],
                rows: s.categories.map((c) => [c.label, c.count ?? "unknown", c.share ?? "—", c.denominator]),
              }}
            >
              {bars.length === 0 ? (
                <p className="px-3 py-10 text-center text-[13px] text-muted">Nothing selected. Choose at least one period and one category.</p>
              ) : (
                <ResponsiveContainer width="100%" height={Math.max(120, bars.length * 38 + 24)}>
                  <BarChart accessibilityLayer={false} data={bars} layout="vertical" margin={{ top: 4, right: 96, bottom: 0, left: 8 }}>
                    <CartesianGrid horizontal={false} stroke={AXIS.grid} />
                    <XAxis type="number" allowDecimals={false} tick={tick} tickLine={false} axisLine={false} />
                    <YAxis type="category" dataKey="name" width={170} tick={{ ...tick, fill: "#1e2a3b" }} tickLine={false} axisLine={false} />
                    <Tooltip content={<ChartTooltip />} cursor={{ fill: "#eef1f5" }} />
                    <Bar dataKey="count" name={ds.unit} fill={SERIES.primary} radius={[0, 4, 4, 0]} maxBarSize={20} cursor="pointer" onClick={(d: { payload?: { code?: string } }) => setFocus(d.payload?.code ?? null)}>
                      <LabelList dataKey="label" position="right" style={{ fill: "#1e2a3b", fontSize: 11 }} />
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              )}
            </ChartCard>

            <Card aria-labelledby="periods-title">
              <CardHeader id="periods-title" title="By period" />
              {/* Focusable so keyboard users can scroll the wide table on a phone. */}
              <div className="overflow-x-auto px-4 pb-3" tabIndex={0} role="region" aria-labelledby="periods-title">
                <table className="w-full min-w-[520px] text-left text-[13px]">
                  <caption className="sr-only">Recorded counts by period and category</caption>
                  <thead>
                    <tr className="border-b border-line text-xs text-muted">
                      <th scope="col" className="py-1.5 font-medium">Period</th>
                      {s.categories.map((c) => (
                        <th key={c.code} scope="col" className="py-1.5 text-right font-medium">{c.label}</th>
                      ))}
                      <th scope="col" className="py-1.5 text-right font-medium">Selected total</th>
                      <th scope="col" className="py-1.5 text-right font-medium">Published total</th>
                    </tr>
                  </thead>
                  <tbody>
                    {s.by_period.map((p) => (
                      <tr key={p.period} className="border-b border-line last:border-0">
                        <th scope="row" className="py-1.5 font-mono font-normal">{p.period}</th>
                        {s.categories.map((c) => (
                          <td key={c.code} className="py-1.5 text-right font-mono">{p.values[c.code] ?? "unknown"}</td>
                        ))}
                        <td className="py-1.5 text-right font-mono">{p.known_total}</td>
                        <td className="py-1.5 text-right font-mono text-muted">{p.published_total ?? "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {s.comparisons.length ? (
                  <div className="mt-3">
                    <p className="mb-1 text-[13px] font-medium text-ink">
                      Change {s.comparisons[0]!.from_period} → {s.comparisons[0]!.to_period}
                    </p>
                    <ul className="space-y-1 text-[13px]">
                      {s.comparisons.map((c) => (
                        <li key={c.code} className="flex flex-wrap gap-x-2">
                          <span className="text-ink">{c.label}:</span>
                          <span className="font-mono">
                            {c.from_value ?? "unknown"} → {c.to_value ?? "unknown"}
                          </span>
                          {c.change_pct !== null ? (
                            <span className="font-mono text-ink">({c.change_pct > 0 ? "+" : ""}{c.change_pct}%)</span>
                          ) : (
                            <span className="text-xs text-muted">no % change: {c.reason.toLowerCase()}</span>
                          )}
                        </li>
                      ))}
                    </ul>
                  </div>
                ) : null}
              </div>
            </Card>

            <Card aria-labelledby="rows-title">
              <CardHeader
                id="rows-title"
                title={focus ? `Supporting rows: ${ds.categories.find((c) => c.code === focus)?.label ?? focus}` : "Supporting rows"}
                actions={focus ? <Button size="sm" variant="ghost" onClick={() => setFocus(null)}>Show all</Button> : <span className="text-xs text-muted">Select a bar to filter</span>}
              />
              <div className="max-h-80 overflow-auto px-4 pb-3" tabIndex={0} role="region" aria-labelledby="rows-title">
                <table className="w-full text-left text-[13px]">
                  <caption className="sr-only">Snapshot rows counted in this view</caption>
                  <thead>
                    <tr className="border-b border-line text-xs text-muted">
                      <th scope="col" className="py-1.5 font-medium">Line</th>
                      <th scope="col" className="py-1.5 font-medium">Period</th>
                      <th scope="col" className="py-1.5 font-medium">As published</th>
                      <th scope="col" className="py-1.5 text-right font-medium">Value</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((r) => (
                      <tr key={r.line} className="border-b border-line last:border-0">
                        <td className="py-1.5 font-mono text-muted">{r.line}</td>
                        <td className="py-1.5 font-mono">{r.period}</td>
                        <td className="py-1.5">{r.original_label}</td>
                        <td className="py-1.5 text-right font-mono">{r.value ?? "suppressed"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          </div>
          <div className="min-w-0 space-y-4">
            <SourcePanel ds={ds} />
            <QualityPanel ds={ds} />
          </div>
        </div>
      ) : null}
    </>
  );
}
