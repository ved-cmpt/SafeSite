import { ClipboardCheck, HardHat, Settings2, ShieldCheck, type LucideIcon } from "lucide-react";

import { CheckList, Section, SectionIntro } from "./primitives";

const ROLES: { icon: LucideIcon; role: string; line: string; can: string[] }[] = [
  {
    icon: HardHat,
    role: "Worker",
    line: "Reports what they see and fixes what they’re assigned.",
    can: ["Report hazards, incidents and near misses", "Follow their own reports and actions", "Submit finished work for verification"],
  },
  {
    icon: ClipboardCheck,
    role: "Supervisor",
    line: "Runs triage and follow-up for their sites.",
    can: ["Review reports and propose risk ratings", "Assign actions with owners and due dates", "Schedule and run inspections"],
  },
  {
    icon: ShieldCheck,
    role: "HSE coordinator",
    line: "Owns the independent check and the decision to close.",
    can: ["Review high and critical ratings", "Verify actions they didn’t own or complete", "Close hazards, incidents and inspections"],
  },
  {
    icon: Settings2,
    role: "Administrator",
    line: "Sets up the workspace and makes no safety decisions.",
    can: ["Manage sites and people", "Maintain inspection templates", "View dashboards, reports and exports"],
  },
];

export function Roles() {
  return (
    <Section id="roles" labelledBy="roles-title" tone="slate">
      <SectionIntro id="roles-title" label="Roles" title="Four roles, each with a clear job.">
        Permissions are checked on the server for every request, not just hidden in the interface.
      </SectionIntro>

      <ul className="mt-12 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:mt-16 lg:grid-cols-4">
        {ROLES.map((r) => (
          <li key={r.role} className="flex flex-col rounded-xl border border-line bg-surface p-6">
            <r.icon className="size-6 text-navy-900" aria-hidden strokeWidth={1.75} />
            <h3 className="lp-h3 mt-4 text-navy-900">{r.role}</h3>
            <p className="lp-small mt-2 text-muted">{r.line}</p>
            <div className="mt-6 border-t border-line pt-4">
              <p className="lp-label text-muted">Can do</p>
              <CheckList className="lp-small mt-4 text-ink" items={r.can} />
            </div>
          </li>
        ))}
      </ul>
    </Section>
  );
}
