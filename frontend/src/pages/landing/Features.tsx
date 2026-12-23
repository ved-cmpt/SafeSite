import clsx from "clsx";

import { CheckList, Section, SectionIntro, Shot, ShotCard, type ShotName } from "./primitives";

const FEATURES: { id: string; tag: string; title: string; text: string; points: string[]; shot: ShotName; alt: string }[] = [
  {
    id: "feature-reporting",
    tag: "01 · Reporting",
    title: "Hazard and incident reporting",
    text: "Anyone on site can report a hazard, incident or near miss from a phone in about a minute. Reports land in a register scoped to the sites each person works on.",
    points: [
      "Five short required fields, with large targets on phones",
      "Each record gets a reference and a status that says what happens next",
      "Filter by site, category, risk and stage, then export the list as CSV",
    ],
    shot: "feature-register",
    alt: "Hazard register: references, titles, sites, categories, risk chips with shape and score, statuses and open action counts, with filters above.",
  },
  {
    id: "feature-risk",
    tag: "02 · Risk",
    title: "Illustrative 5×5 risk assessment",
    text: "Supervisors rate likelihood against severity. The server calculates the score, and high or critical ratings wait for an HSE coordinator to review them.",
    points: [
      "Bands shown as text and shape, never colour alone",
      "Every rating is kept with its rationale and assessor",
      "Labelled illustrative: a common convention, not a calibrated method",
    ],
    shot: "feature-risk",
    alt: "Rate risk dialog: a 5 by 5 matrix of likelihood by severity with Likely × Major selected, previewed as High 16, and fields for assessment type and control type.",
  },
  {
    id: "feature-inspections",
    tag: "03 · Inspections",
    title: "Inspections that create actions",
    text: "Run template-based inspections on site. A failed item can’t be waved through: it needs a corrective action, a linked hazard or a recorded HSE decision before review.",
    points: [
      "Pass, fail or N/A per item; failures need a note",
      "Versioned templates, so past inspections keep their questions",
      "The inspection can’t close until its actions are resolved",
    ],
    shot: "feature-inspection",
    alt: "Inspection of an excavator: a notice that two failed items need an action, a hazard or an HSE disposition; a failed item with its linked corrective action; and a pass, fail and N/A summary.",
  },
  {
    id: "feature-verification",
    tag: "04 · Verification",
    title: "Independent verification and audit history",
    text: "When the owner marks a fix done, an HSE coordinator who neither owns nor completed it verifies the work, or sends it back with a reason.",
    points: ["Closure is blocked while a required action is unverified", "History shows who did what, when, and what changed", "Rejecting, reopening or cancelling needs a reason"],
    shot: "feature-verify",
    alt: "Corrective action awaiting verification: details, completion note, progress steps ending in Independently verified, and a history of each change.",
  },
];

export function Features() {
  return (
    <Section id="product" labelledBy="product-title">
      <SectionIntro id="product-title" label="Product" title="One record, from first report to verified fix.">
        Four parts of the same workflow, each built around what has to happen next.
      </SectionIntro>

      <div className="mt-12 space-y-16 lg:mt-16 lg:space-y-24">
        {FEATURES.map((f, i) => (
          <article key={f.id} aria-labelledby={f.id} className="grid grid-cols-1 items-center gap-8 lg:grid-cols-12">
            <div className={clsx("lg:col-span-5", i % 2 === 1 ? "lg:order-2 lg:col-start-8" : "lg:pr-8")}>
              <p className="lp-label text-muted tabular-nums">{f.tag}</p>
              <h3 id={f.id} className="lp-h3 mt-4 text-navy-900">
                {f.title}
              </h3>
              <p className="lp-body mt-2 text-muted">{f.text}</p>
              <CheckList className="lp-body mt-6 text-ink" items={f.points} />
            </div>
            <div className={clsx("lg:col-span-7", i % 2 === 1 ? "lg:order-1 lg:col-start-1 lg:row-start-1" : "")}>
              <ShotCard>
                <Shot name={f.shot} alt={f.alt} sizes="(min-width: 1200px) 640px, (min-width: 1024px) calc(58vw - 56px), calc(100vw - 32px)" />
              </ShotCard>
            </div>
          </article>
        ))}
      </div>
    </Section>
  );
}
