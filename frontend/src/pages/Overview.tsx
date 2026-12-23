import { keepPreviousData, useQuery } from "@tanstack/react-query";
import clsx from "clsx";
import { AlertTriangle, ArrowRight, ClipboardCheck, Clock, LineChart, ShieldCheck, SquareCheckBig } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link, useNavigate } from "react-router";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { useGuide } from "@/app/GuidedDemo";
import { useMe, useSiteFilter } from "@/app/session";
import { AXIS, ChartCard, ChartTooltip, LegendItem, SERIES } from "@/components/ChartCard";
import { ExportLinks } from "@/components/ExportLinks";
import { RiskShape } from "@/components/Risk";
import { Card, CardHeader, EmptyState, ErrorState, Field, Input, PageHeader, Select, Skeleton, StatusBadge } from "@/components/ui";
import { ActionRow } from "@/features/shared/LinkedActions";
import { api } from "@/lib/api";
import { formatDate, localToday } from "@/lib/format";
import { BAND_LABELS, HAZARD_CATEGORIES, INCIDENT_KINDS, label } from "@/lib/labels";
import type { Action, Band, Dashboard, Hazard, Page } from "@/lib/types";

const BAND_FILL: Record<Band, string> = { low: "#1b6e46", moderate: "#c48a00", high: "#d4620f", critical: "#b42318" };

function Stat({ label: text, value, hint, to, tone, icon }: { label: string; value: ReactNode; hint?: ReactNode; to?: string; tone?: "danger" | "warn"; icon: ReactNode }) {
  const body = (
    <>
      <div className="flex items-center justify-between">
        <p className="text-[13px] text-muted">{text}</p>
        <span className={clsx("text-subtle", tone === "danger" && "text-danger", tone === "warn" && "text-warn")}>{icon}</span>
      </div>
      <p className={clsx("mt-1 font-mono text-[28px] leading-none font-semibold tracking-tight", tone === "danger" ? "text-danger" : "text-ink")}>{value}</p>
      {hint ? <p className="mt-1.5 text-xs text-muted">{hint}</p> : null}
    </>
  );
  return to ? (
    <Link to={to} className="block rounded-lg border border-line bg-surface p-4 shadow-card hover:border-line-strong">
      {body}
    </Link>
  ) : (
    <div className="rounded-lg border border-line bg-surface p-4 shadow-card">{body}</div>
  );
}

/** A link to the list that holds exactly the records a chart segment counts, with the same filters. */
function drill(base: "hazards" | "incidents", params: Record<string, string | null | undefined>): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v) q.set(k, v);
  return `/app/${base}?${q.toString()}`;
}

function weekLabel(iso: string) {
  return formatDate(iso).replace(/, \d{4}$/, "");
}

function DrillList({ label: text, items }: { label: string; items: { text: string; count: number; to: string }[] }) {
  return (
    <nav aria-label={text} className="flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-line px-4 pt-2 text-xs">
      <span className="text-muted">{text}:</span>
      {items.map((i) => (
        <Link key={i.text} to={i.to} className="inline-flex min-h-6 items-center gap-1 text-link underline-offset-2 hover:underline">
          {i.text} <span className="font-mono">({i.count})</span>
        </Link>
      ))}
    </nav>
  );
}

function Analytics() {
  const me = useMe();
  const navigate = useNavigate();
  const { siteId } = useSiteFilter();
  const [from, setFrom] = useState(localToday(-89));
  const [to, setTo] = useState(localToday());
  const [category, setCategory] = useState("");
  const query = { site_id: siteId, from, to, category };
  const q = useQuery({ queryKey: ["dashboard", query], queryFn: () => api<Dashboard>("/dashboard", { query }), placeholderData: keepPreviousData });

  if (q.isPending) return <Skeleton rows={10} />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => void q.refetch()} />;
  const d = q.data;
  const rate = d.period.verified_closure_rate;
  const pass = d.period.inspection_pass;
  const incidents = d.incidents_over_time.map((w) => {
    const near = Number(w.near_miss ?? 0);
    const total = Object.entries(w).reduce((sum, [k, v]) => (k === "week" ? sum : sum + Number(v)), 0);
    return { week: weekLabel(w.week), "Near misses": near, Incidents: total - near };
  });
  const categories = d.hazard_category_totals.filter((c) => c.count > 0).map((c) => ({ code: c.category, name: label(HAZARD_CATEGORIES, c.category), count: c.count }));
  const span = { from: d.filters.from, to: d.filters.to };
  const hazardLink = (extra: Record<string, string>) => drill("hazards", { status: "reported", ...span, category: d.filters.category, ...extra });
  const bandLink = (band: string) => drill("hazards", { status: "rated_scope", ...span, category: d.filters.category, risk_band: band });
  const kinds = Object.entries(d.period.incidents_by_kind);
  const bands = d.risk_distribution.bands.map((b) => ({ band: b.band, name: BAND_LABELS[b.band] ?? b.band, count: b.count }));
  const tick = { fill: AXIS.tick, fontSize: 11 };

  return (
    <div className={clsx("space-y-4", q.isPlaceholderData && "opacity-70")}>
      <Card className="grid grid-cols-2 gap-3 p-3 sm:flex sm:flex-row sm:items-end">
        <Field id="d-from" label="From" required className="sm:w-40">
          <Input id="d-from" type="date" value={from} max={to} onChange={(e) => e.target.value && setFrom(e.target.value)} />
        </Field>
        <Field id="d-to" label="To (inclusive)" required className="sm:w-40">
          <Input id="d-to" type="date" value={to} min={from} onChange={(e) => e.target.value && setTo(e.target.value)} />
        </Field>
        <Field id="d-cat" label="Hazard category" className="col-span-2 sm:w-48">
          <Select id="d-cat" value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="">All categories</option>
            {Object.entries(HAZARD_CATEGORIES).map(([v, t]) => (
              <option key={v} value={v}>
                {t}
              </option>
            ))}
          </Select>
        </Field>
        <div className="col-span-2 flex flex-col gap-1.5 sm:ml-auto sm:items-end">
          {me.permissions.export ? (
            <ExportLinks
              query={new URLSearchParams({ source: "demo", from: d.filters.from, to: d.filters.to, ...(d.filters.site_id ? { site_id: d.filters.site_id } : {}) }).toString()}
              label="Download analysis of these records"
            />
          ) : null}
          {me.permissions.export && d.filters.category ? (
            <p className="text-xs text-muted">Downloads compare all categories for these sites and dates.</p>
          ) : null}
          <p className="text-xs text-muted sm:pb-2">Dates in {d.filters.timezone.replace("_", " ")} · backlog figures are as of now</p>
        </div>
      </Card>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Open hazards" value={d.backlog.open_hazards} hint={`${d.backlog.awaiting_hse_review} awaiting HSE review`} to="/app/hazards" icon={<AlertTriangle className="size-4" aria-hidden />} />
        <Stat label="Overdue actions" value={d.backlog.overdue_actions} hint={`of ${d.backlog.open_actions} open`} to="/app/actions?view=overdue" tone={d.backlog.overdue_actions ? "danger" : undefined} icon={<Clock className="size-4" aria-hidden />} />
        <Stat
          label="Verified closure rate"
          value={rate.rate === null ? <span className="text-[18px] text-muted">Unavailable</span> : `${rate.rate}%`}
          hint={rate.denominator ? `${rate.verified} of ${rate.denominator} actions created in period` : "No actions created in period, so no rate (not 0%)"}
          icon={<ShieldCheck className="size-4" aria-hidden />}
        />
        <Stat
          label="Inspection pass rate"
          value={pass.percentage === null ? <span className="text-[18px] text-muted">Unavailable</span> : `${pass.percentage}%`}
          hint={pass.inspections ? `${pass.inspections} inspections · N/A excluded` : "No inspection answers in period, so no rate (not 0%)"}
          to="/app/inspections"
          icon={<SquareCheckBig className="size-4" aria-hidden />}
        />
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <ChartCard
          title="Incidents and near misses by week"
          subtitle={`${d.period.incidents_reported} reported, ${d.period.near_misses} near misses · by date occurred`}
          legend={
            <>
              <LegendItem color={SERIES.primary}>Incidents</LegendItem>
              <LegendItem color={SERIES.secondary}>Near misses</LegendItem>
            </>
          }
          table={{ columns: ["Week of", "Incidents", "Near misses"], rows: incidents.map((w) => [w.week, w.Incidents, w["Near misses"]]) }}
          footer={
            <DrillList
              label="Open the incidents counted"
              items={[
                ...kinds.filter(([, n]) => n > 0).map(([kind, n]) => ({ text: label(INCIDENT_KINDS, kind), count: n, to: drill("incidents", { status: "reported", ...span, kind }) })),
                { text: "All", count: d.period.incidents_reported, to: drill("incidents", { status: "reported", ...span }) },
              ]}
            />
          }
        >
          <ResponsiveContainer width="100%" height={220}>
            <BarChart accessibilityLayer={false} data={incidents} margin={{ top: 8, right: 8, bottom: 0, left: -18 }}>
              <CartesianGrid vertical={false} stroke={AXIS.grid} />
              <XAxis dataKey="week" tick={tick} tickLine={false} axisLine={{ stroke: AXIS.grid }} interval="preserveStartEnd" minTickGap={18} />
              <YAxis allowDecimals={false} tick={tick} tickLine={false} axisLine={false} />
              <Tooltip content={<ChartTooltip />} cursor={{ fill: "#eef1f5" }} />
              <Bar dataKey="Incidents" stackId="a" fill={SERIES.primary} stroke="#fff" strokeWidth={1} maxBarSize={22} />
              <Bar dataKey="Near misses" stackId="a" fill={SERIES.secondary} stroke="#fff" strokeWidth={1} radius={[4, 4, 0, 0]} maxBarSize={22} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard
          title="Risk distribution"
          subtitle={`Current rating of ${d.period.hazards_reported} hazards observed in period · ${d.risk_distribution.unassessed} unassessed`}
          table={{
            columns: ["Band", "Hazards"],
            rows: [...bands.map((b) => [b.name, b.count] as (string | number)[]), ["Unassessed", d.risk_distribution.unassessed]],
            links: [...bands.map((b) => bandLink(b.band)), bandLink("unassessed")],
          }}
        >
          <div className="grid grid-cols-[minmax(0,1fr)] gap-2 px-2 pt-2">
            {[...bands, { band: null, name: "Unassessed", count: d.risk_distribution.unassessed }].map((b) => {
              const max = Math.max(1, ...bands.map((x) => x.count), d.risk_distribution.unassessed);
              return (
                <Link
                  key={b.name}
                  to={bandLink(b.band ?? "unassessed")}
                  tabIndex={-1}
                  className="grid grid-cols-[96px_1fr_36px] items-center gap-2 rounded text-[13px] hover:bg-hover"
                >
                  <span className="inline-flex items-center gap-1.5 text-ink">
                    {b.band ? <RiskShape band={b.band as Band} className="size-3.5" /> : <span className="size-3.5 rounded-full border border-dashed border-muted" />}
                    {b.name}
                  </span>
                  <span className="h-5 rounded-r-[4px] bg-hover">
                    <span
                      className="block h-full rounded-r-[4px]"
                      style={{ width: `${(b.count / max) * 100}%`, background: b.band ? BAND_FILL[b.band as Band] : "#a9b6ca" }}
                      title={`${b.name}: ${b.count}`}
                    />
                  </span>
                  <span className="text-right font-mono text-ink">{b.count}</span>
                </Link>
              );
            })}
          </div>
        </ChartCard>

        <ChartCard
          title="Hazards by category"
          subtitle="Reported in period, by date observed · select a bar to open the records"
          table={{ columns: ["Category", "Hazards"], rows: categories.map((c) => [c.name, c.count]), links: categories.map((c) => hazardLink({ category: c.code })) }}
          footer={<DrillList label="Open the hazards counted" items={[{ text: "All in period", count: d.period.hazards_reported, to: hazardLink({}) }]} />}
        >
          {categories.length === 0 ? (
            <p className="px-3 py-10 text-center text-[13px] text-muted">No hazards reported in this period.</p>
          ) : (
            <ResponsiveContainer width="100%" height={Math.max(140, categories.length * 30 + 20)}>
              <BarChart accessibilityLayer={false} data={categories} layout="vertical" margin={{ top: 4, right: 24, bottom: 0, left: 8 }}>
                <CartesianGrid horizontal={false} stroke={AXIS.grid} />
                <XAxis type="number" allowDecimals={false} tick={tick} tickLine={false} axisLine={false} />
                <YAxis type="category" dataKey="name" width={92} tick={{ ...tick, fill: "#1e2a3b" }} tickLine={false} axisLine={false} />
                <Tooltip content={<ChartTooltip />} cursor={{ fill: "#eef1f5" }} />
                <Bar
                  dataKey="count"
                  name="Hazards"
                  fill={SERIES.primary}
                  radius={[0, 4, 4, 0]}
                  maxBarSize={18}
                  cursor="pointer"
                  onClick={(e: { payload?: { code?: string } }) => e.payload?.code && navigate(hazardLink({ category: e.payload.code }))}
                />
              </BarChart>
            </ResponsiveContainer>
          )}
        </ChartCard>

        <ChartCard title="Open action aging" subtitle="Days since the action was created, open actions only" table={{ columns: ["Age", "Actions"], rows: d.action_aging.map((a) => [a.bucket, a.count]) }}>
          <ResponsiveContainer width="100%" height={200}>
            <BarChart accessibilityLayer={false} data={d.action_aging} margin={{ top: 8, right: 8, bottom: 0, left: -18 }}>
              <CartesianGrid vertical={false} stroke={AXIS.grid} />
              <XAxis dataKey="bucket" tick={tick} tickLine={false} axisLine={{ stroke: AXIS.grid }} />
              <YAxis allowDecimals={false} tick={tick} tickLine={false} axisLine={false} />
              <Tooltip content={<ChartTooltip />} cursor={{ fill: "#eef1f5" }} />
              <Bar dataKey="count" name="Open actions" fill={SERIES.primary} radius={[4, 4, 0, 0]} maxBarSize={44} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>

      <Card aria-labelledby="by-site">
        <CardHeader id="by-site" title="Open and overdue actions by site" />
        <table className="w-full text-left text-[13px]">
          <caption className="sr-only">Open and overdue actions by site</caption>
          <thead>
            <tr className="border-b border-line text-xs text-muted">
              <th scope="col" className="px-4 py-2 font-medium">Site</th>
              <th scope="col" className="px-4 py-2 text-right font-medium">Open</th>
              <th scope="col" className="px-4 py-2 text-right font-medium">Overdue</th>
              <th scope="col" className="hidden w-1/3 px-4 py-2 font-medium sm:table-cell">
                <span className="sr-only">Share overdue</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {d.overdue_by_site.map((s) => (
              <tr key={s.site_id} className="border-b border-line last:border-0">
                <th scope="row" className="px-4 py-2 font-normal text-ink">{s.site}</th>
                <td className="px-4 py-2 text-right font-mono">{s.open}</td>
                <td className={clsx("px-4 py-2 text-right font-mono", s.overdue && "font-semibold text-danger")}>{s.overdue}</td>
                <td className="hidden px-4 py-2 sm:table-cell">
                  <span className="block h-2 rounded-full bg-hover" aria-hidden>
                    <span className="block h-2 rounded-full bg-danger" style={{ width: s.open ? `${(s.overdue / s.open) * 100}%` : 0 }} />
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  );
}

/** Workers get a simple home: their actions and their reports. */
function WorkerHome() {
  const { siteId } = useSiteFilter();
  const actions = useQuery({ queryKey: ["actions", "mine-open", siteId], queryFn: () => api<Page<Action>>("/actions", { query: { mine: true, status: "open", sort: "due_date", site_id: siteId } }) });
  const reports = useQuery({ queryKey: ["hazards", "mine", siteId], queryFn: () => api<Page<Hazard>>("/hazards", { query: { mine: true, page_size: 5, status: "", site_id: siteId } }) });
  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
      <Card aria-labelledby="my-actions">
        <CardHeader id="my-actions" title="My open actions" actions={<Link to="/app/actions" className="text-[13px] text-link hover:underline">All</Link>} />
        {actions.isPending ? <Skeleton rows={3} /> : null}
        {actions.isError ? <ErrorState error={actions.error} onRetry={() => void actions.refetch()} /> : null}
        {actions.data?.items.length === 0 ? <EmptyState title="Nothing assigned to you">Nice. New assignments show up here and in your inbox.</EmptyState> : null}
        <ul className="divide-y divide-line">{actions.data?.items.map((a) => <ActionRow key={a.id} a={a} />)}</ul>
      </Card>
      <Card aria-labelledby="my-reports">
        <CardHeader id="my-reports" title="My recent reports" actions={<Link to="/app/hazards?mine=true&status=" className="text-[13px] text-link hover:underline">All</Link>} />
        {reports.isPending ? <Skeleton rows={3} /> : null}
        {reports.data?.items.length === 0 ? <EmptyState title="No reports yet" /> : null}
        <ul className="divide-y divide-line">
          {reports.data?.items.map((h) => (
            <li key={h.id} className="flex items-center gap-3 px-4 py-2.5">
              <Link to={`/app/hazards/${h.id}`} className="min-w-0 flex-1 truncate text-[13px] text-ink hover:underline">
                <span className="ref-id mr-2 text-muted">{h.reference}</span>
                {h.title}
              </Link>
              <StatusBadge status={h.status} />
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}

function EntryPoints() {
  const guide = useGuide();
  const navigate = useNavigate();
  const me = useMe();
  const go = (tour: "trends" | "inspection", to: string) => {
    guide.start(tour);
    navigate(to);
  };
  const startInspection = me.walkthrough?.start_inspection_id;
  return (
    <div className="mb-4 grid grid-cols-1 gap-3 sm:grid-cols-2" data-testid="entry-points">
      <button type="button" onClick={() => go("trends", "/app")} className="group flex items-start gap-3 rounded-lg border border-line bg-surface p-4 text-left shadow-card hover:border-line-strong">
        <span className="rounded-md bg-navy-50 p-2 text-navy-800">
          <LineChart className="size-5" aria-hidden />
        </span>
        <span className="min-w-0">
          <span className="block text-[14px] font-semibold text-ink">Analyze trends</span>
          <span className="mt-0.5 block text-[13px] text-muted">From a chart to the records behind it, then public statistics and a saved finding. 5 steps.</span>
        </span>
        <ArrowRight className="ml-auto size-4 shrink-0 self-center text-subtle group-hover:text-ink" aria-hidden />
      </button>
      <button
        type="button"
        onClick={() => go("inspection", startInspection ? `/app/inspections/${startInspection}` : "/app/inspections")}
        className="group flex items-start gap-3 rounded-lg border border-line bg-surface p-4 text-left shadow-card hover:border-line-strong"
      >
        <span className="rounded-md bg-navy-50 p-2 text-navy-800">
          <ClipboardCheck className="size-5" aria-hidden />
        </span>
        <span className="min-w-0">
          <span className="block text-[14px] font-semibold text-ink">Review an inspection</span>
          <span className="mt-0.5 block text-[13px] text-muted">Take a failed item through an action, a return and independent verification. 5 steps.</span>
        </span>
        <ArrowRight className="ml-auto size-4 shrink-0 self-center text-subtle group-hover:text-ink" aria-hidden />
      </button>
    </div>
  );
}

export default function Overview() {
  const me = useMe();
  const first = me.user.display_name.split(" ")[0];
  return (
    <>
      <PageHeader title={me.permissions.analytics ? "Overview" : `Hi, ${first}`} meta={me.permissions.analytics ? `${me.workspace.name} · ${me.user.role_label}` : "Your safety work at a glance"} />
      {me.workspace.is_demo ? <EntryPoints /> : null}
      {me.permissions.analytics ? <Analytics /> : <WorkerHome />}
    </>
  );
}
