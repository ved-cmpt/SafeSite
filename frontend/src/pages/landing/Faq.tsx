import clsx from "clsx";
import { ChevronDown } from "lucide-react";
import { useId, useState, type ReactNode } from "react";

import { GITHUB_URL, Section, SectionIntro } from "./primitives";

const QUESTIONS: { q: string; a: ReactNode }[] = [
  {
    q: "What is SafeSite?",
    a: "A web app for construction safety follow-through. Hazard reports, incidents and near misses, inspections and corrective actions live in one place, and every finding moves through the same steps: report, assess, act, verify, close.",
  },
  {
    q: "Is the data real?",
    a: "No. Every company, site, person and record in the demo is fictional, generated from a fixed seed: four sites (one archived), eight people, 24 hazards, 12 incidents, 6 inspections and 30 corrective actions. Exports carry a synthetic-data label.",
  },
  {
    q: "Do I need an account?",
    a: "No. Try the demo creates a private workspace for your browser session, with no sign-up and no personal details. You can switch between eight fictional personas to see each role.",
  },
  {
    q: "Can workers use it on a phone?",
    a: "Yes. On a phone, reporting is one tap from the bottom bar, forms use large fields with the submit button pinned to the bottom of the screen, and registers turn into cards.",
  },
  {
    q: "How does risk rating work?",
    a: "Likelihood (1–5) is multiplied by severity (1–5) on the server. Scores map to Low (1–4), Moderate (5–9), High (10–16) and Critical (20–25), and high or critical ratings need an HSE coordinator’s review. The matrix is illustrative: a common convention, not a calibrated or authoritative method.",
  },
  {
    q: "Who can close a record?",
    a: "Only an HSE coordinator, and only once every required corrective action is verified. Verification must come from an HSE coordinator who neither owns nor completed the action. Supervisors can mark a hazard ready for closure but can’t close it.",
  },
  {
    q: "Is this a compliance or emergency system?",
    a: "No. SafeSite demonstrates a safety follow-through workflow. It isn’t a certified safety management system, it doesn’t determine legal compliance, and it doesn’t monitor or respond to emergencies. In an emergency, follow your site’s procedures and call your local emergency number.",
  },
  {
    q: "How is my demo data isolated?",
    a: "Each visitor gets a separate workspace. Every record is tied to it in the database, so other visitors can’t read or link to your records, even by ID. A workspace is deleted after 2 hours without activity or 24 hours in total.",
  },
];

function Item({ q, a }: { q: string; a: ReactNode }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  return (
    <div className="border-b border-line">
      <h3>
        <button
          type="button"
          id={`${id}-q`}
          aria-expanded={open}
          aria-controls={`${id}-a`}
          onClick={() => setOpen((v) => !v)}
          className="lp-body flex w-full items-center justify-between gap-6 py-6 text-left font-semibold text-navy-900 hover:text-link"
        >
          {q}
          <ChevronDown className={clsx("size-5 shrink-0 text-muted transition-transform duration-150", open && "rotate-180")} aria-hidden />
        </button>
      </h3>
      <div id={`${id}-a`} role="region" aria-labelledby={`${id}-q`} hidden={!open} className="lp-body -mt-2 max-w-[640px] pb-6 text-muted">
        {a}
      </div>
    </div>
  );
}

export function Faq() {
  return (
    <Section id="faq" labelledBy="faq-title">
      <div className="grid grid-cols-1 gap-12 lg:grid-cols-12 lg:gap-8">
        <div className="lg:col-span-4">
          <SectionIntro id="faq-title" label="FAQ" title="Questions, answered plainly." />
          <p className="lp-body mt-4 text-muted">
            Something else?{" "}
            <a href={`${GITHUB_URL}/issues`} className="font-medium text-link underline-offset-2 hover:underline">
              Open an issue on GitHub
            </a>
            .
          </p>
        </div>
        <div className="border-t border-line lg:col-span-8">
          {QUESTIONS.map((x) => (
            <Item key={x.q} q={x.q} a={x.a} />
          ))}
        </div>
      </div>
    </Section>
  );
}
