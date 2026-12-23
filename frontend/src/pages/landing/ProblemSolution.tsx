import { Minus } from "lucide-react";

import { CheckList, Section, SectionIntro, Shot, ShotCard } from "./primitives";

/** A stylised spreadsheet: the way many sites track findings today. Fictional rows. */
function SpreadsheetBefore() {
  const rows = [
    ["14", "Guardrail missing, L3 east", "?", "", "yes?"],
    ["15", "Lead across stair landing", "Mike (days)", "ASAP", ""],
    ["16", "Floor opening near stair 2", "", "", "see email"],
    ["17", "Excavator near services", "Tom?", "Fri", ""],
    ["18", "Dust from cutting", "", "", ""],
  ];
  return (
    <div className="flex h-full flex-col overflow-hidden rounded-lg border border-line bg-surface shadow-card" aria-hidden>
      <div className="flex items-center gap-2 border-b border-line bg-canvas px-4 py-2">
        <span className="size-2 rounded-sm bg-[#1b6e46]" />
        <span className="truncate font-mono text-[12px] text-muted">site_issues_wk49_FINAL(2).xlsx</span>
      </div>
      <table className="w-full table-fixed border-collapse font-mono text-[11px] text-ink sm:text-[12px]">
        <colgroup>
          <col className="w-8" />
          <col />
          <col className="w-[22%]" />
          <col className="w-[14%]" />
          <col className="w-[18%]" />
        </colgroup>
        <thead>
          <tr className="bg-canvas text-left text-muted">
            {["#", "Issue", "Owner", "Due", "Closed?"].map((h) => (
              <th key={h} className="truncate border border-line px-2 py-1.5 font-semibold">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r[0]}>
              {r.map((c, i) => (
                <td key={i} className={i === 0 ? "border border-line px-2 py-2 text-muted" : "truncate border border-line px-2 py-2"}>
                  {c}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <div className="flex-1 bg-[linear-gradient(var(--color-line)_1px,transparent_1px)] bg-[length:100%_33px]" />
    </div>
  );
}

export function ProblemSolution() {
  return (
    <Section labelledBy="problem-title" tone="slate">
      <SectionIntro id="problem-title" label="Why SafeSite" title="Spreadsheets record the problem. Nobody owns the fix.">
        On most sites a safety finding is written down in three places and followed up in none.
      </SectionIntro>

      <div className="mt-12 grid grid-cols-1 gap-6 lg:mt-16 lg:grid-cols-12 lg:gap-8">
        <article aria-labelledby="before-title" className="flex flex-col rounded-xl border border-line bg-surface p-6 lg:col-span-6 lg:p-8">
          <p className="lp-label flex items-center gap-2 text-muted">
            <span aria-hidden className="size-2 rounded-full bg-line-strong" />
            Today
          </p>
          <h3 id="before-title" className="lp-h3 mt-4 text-navy-900">
            Findings scattered across paper and spreadsheets
          </h3>
          <ul className="lp-body mt-4 space-y-2 text-muted">
            {[
              "Paper cards that sit in a site truck until Friday",
              "A different spreadsheet for every site",
              "Findings lost between shifts",
              "Closed by editing a cell, with no check",
            ].map((t) => (
              <li key={t} className="flex gap-2">
                <Minus className="mt-[3px] size-4 shrink-0 text-subtle" aria-hidden />
                {t}
              </li>
            ))}
          </ul>
          <div className="mt-8 lg:mt-auto lg:pt-8">
            <div className="lg:aspect-[1280/900]">
              <SpreadsheetBefore />
            </div>
          </div>
        </article>

        <article aria-labelledby="after-title" className="flex flex-col rounded-xl border border-line bg-surface p-6 lg:col-span-6 lg:p-8">
          <p className="lp-label flex items-center gap-2 text-navy-900">
            <span aria-hidden className="size-2 rounded-full bg-signal" />
            With SafeSite
          </p>
          <h3 id="after-title" className="lp-h3 mt-4 text-navy-900">
            Every finding has an owner, a deadline and a check
          </h3>
          <CheckList
            className="lp-body mt-4 text-ink"
            items={[
              <>
                <strong className="font-semibold">Owner:</strong> one named person, notified on assignment
              </>,
              <>
                <strong className="font-semibold">Due date:</strong> overdue work shows up by itself
              </>,
              <>
                <strong className="font-semibold">Independent check:</strong> by someone who didn’t do the work
              </>,
              <>
                <strong className="font-semibold">History:</strong> who changed what, and when
              </>,
            ]}
          />
          <div className="mt-8 lg:mt-auto lg:pt-8">
            <ShotCard>
              <Shot
                name="solution-action"
                sizes="(min-width: 1200px) 488px, (min-width: 1024px) calc(50vw - 112px), calc(100vw - 82px)"
                alt="A corrective action awaiting verification, with its owner, due date, priority and control type, and Verify and Reject buttons for the HSE coordinator."
              />
            </ShotCard>
          </div>
        </article>
      </div>
    </Section>
  );
}
