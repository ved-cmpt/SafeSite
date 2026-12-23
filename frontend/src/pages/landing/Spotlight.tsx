import { BrowserFrame, Section, SectionIntro, Shot, shot } from "./primitives";

const METRICS = [
  {
    key: "open",
    name: "Open hazards",
    text: "Hazards reported and not yet closed or voided: under review, waiting on actions or ready for closure.",
  },
  {
    key: "overdue",
    name: "Overdue actions",
    text: "Open corrective actions whose due date has passed, counted in the workspace’s own time zone.",
  },
  {
    key: "closure",
    name: "Verified closure rate",
    text: "Of the actions created in the period, cancelled ones aside, the share an HSE coordinator has independently verified.",
  },
] as const;

export function Spotlight() {
  const marks = shot("spotlight-dashboard").marks ?? {};
  return (
    <Section labelledBy="dashboard-title">
      <SectionIntro id="dashboard-title" label="Dashboard" title="Know what’s open, what’s late and what’s actually fixed.">
        Every figure follows the same filters and access rules as the registers, and every chart has a table view with the same numbers.
      </SectionIntro>

      <div className="mt-12 lg:mt-16">
        <BrowserFrame url="safesite.app/dashboard">
          <div className="relative">
            <Shot
              name="spotlight-dashboard"
              sizes="(min-width: 1200px) 1136px, (min-width: 1024px) calc(100vw - 64px), calc(100vw - 32px)"
              alt="Dashboard detail: open hazards, overdue actions, verified closure rate and inspection pass rate cards; charts of weekly incidents, risk distribution, hazard categories and open action age; and open and overdue actions by site."
            />
            {METRICS.map((m, i) => {
              const box = marks[m.key];
              return box ? (
                <span
                  key={m.key}
                  aria-hidden
                  data-marker
                  className="absolute hidden size-6 -translate-x-1/3 -translate-y-1/3 items-center justify-center rounded-full bg-signal font-mono text-[12px] font-semibold text-navy-900 shadow-card ring-2 ring-surface sm:flex"
                  style={{ left: `${box.x}%`, top: `${box.y}%` }}
                >
                  {i + 1}
                </span>
              ) : null;
            })}
          </div>
        </BrowserFrame>

        <dl className="mt-8 grid grid-cols-1 gap-6 sm:grid-cols-3 lg:gap-8">
          {METRICS.map((m, i) => (
            <div key={m.key} className="border-t border-line-strong pt-4">
              <dt className="lp-body flex items-center gap-2 font-semibold text-navy-900">
                <span aria-hidden className="flex size-6 shrink-0 items-center justify-center rounded-full bg-signal font-mono text-[12px] text-navy-900">
                  {i + 1}
                </span>
                {m.name}
              </dt>
              <dd className="lp-small mt-2 text-muted">{m.text}</dd>
            </div>
          ))}
        </dl>
      </div>
    </Section>
  );
}
