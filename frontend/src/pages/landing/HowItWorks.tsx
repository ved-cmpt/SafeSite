import { Section, SectionIntro, Shot, type ShotName } from "./primitives";

const STEPS: { title: string; text: string; shot: ShotName; alt: string }[] = [
  { title: "Report", text: "Anyone on site logs what they saw, where and when, from a phone.", shot: "step-report", alt: "Report form: what did you see, site and category." },
  { title: "Assess", text: "A supervisor rates likelihood × severity. High risk goes to HSE review.", shot: "step-assess", alt: "The 5 by 5 risk matrix with one cell selected." },
  { title: "Act", text: "Corrective actions get an owner and a due date. Overdue work surfaces itself.", shot: "step-act", alt: "Two corrective actions on a hazard, each with an owner, a due date and a status." },
  { title: "Verify", text: "Someone who didn’t do the work checks it before the record can close.", shot: "step-verify", alt: "Edit, Verify, Reject and Cancel action buttons on an action awaiting verification." },
  { title: "Learn", text: "Trends by site and category show where problems keep coming back.", shot: "step-learn", alt: "Hazards by category bar chart." },
];

/**
 * Five steps. The connector runs from the centre of the first node to the centre of the last:
 * each step except the last draws the segment to the next node (horizontal from 1024 px,
 * vertical below).
 */
export function HowItWorks() {
  return (
    <Section id="how-it-works" labelledBy="how-title" tone="slate">
      <SectionIntro id="how-title" label="How it works" title="From report to verified closure in five steps.">
        The same loop for hazards, incidents and inspection findings.
      </SectionIntro>

      <ol className="mt-12 grid grid-cols-1 gap-10 lg:mt-16 lg:grid-cols-5 lg:gap-6">
        {STEPS.map((s, i) => (
          <li key={s.title} className="relative grid grid-cols-[32px_1fr] gap-x-4 lg:block">
            {i < STEPS.length - 1 ? (
              <span
                aria-hidden
                data-connector
                className="absolute top-4 left-4 h-[calc(100%+2.5rem)] w-px bg-line-strong lg:h-px lg:w-[calc(100%+1.5rem)]"
              />
            ) : null}
            <span
              aria-hidden
              data-node
              className="relative z-10 flex size-8 items-center justify-center rounded-full border border-line-strong bg-surface font-mono text-[12px] font-semibold text-navy-900 tabular-nums"
            >
              {String(i + 1).padStart(2, "0")}
            </span>
            <div className="lg:mt-6">
              <h3 className="lp-h3 text-navy-900">
                <span className="sr-only">Step {i + 1}: </span>
                {s.title}
              </h3>
              <p className="lp-small mt-2 text-muted lg:min-h-[84px]">{s.text}</p>
              <div className="mt-4 aspect-[16/10] max-w-sm rounded-lg border border-line bg-surface p-3 lg:max-w-none">
                <div className="relative size-full">
                  <Shot name={s.shot} alt={s.alt} sizes="(min-width: 1024px) 200px, 360px" fill />
                </div>
              </div>
            </div>
          </li>
        ))}
      </ol>
    </Section>
  );
}
