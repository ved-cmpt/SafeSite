import { AlertTriangle, ClipboardCheck, LineChart, ShieldCheck, SquareCheckBig } from "lucide-react";
import { useMeQuery } from "@/app/session";
import { Logo } from "@/components/Logo";
import { LinkButton } from "@/components/ui";
import { StartDemoButton } from "@/pages/StartDemoButton";

const LOOP = [
  { icon: AlertTriangle, title: "Report", text: "Anyone on site logs a hazard or near miss in under a minute, from a phone." },
  { icon: ClipboardCheck, title: "Assess", text: "Supervisors rate likelihood × severity. High risk goes to HSE review." },
  { icon: SquareCheckBig, title: "Act", text: "Corrective actions get an owner and a due date. Overdue work surfaces itself." },
  { icon: ShieldCheck, title: "Verify", text: "Someone independent checks the fix before anything can close." },
  { icon: LineChart, title: "Learn", text: "Trends by site and category show where the same problems keep coming back." },
];

export function Landing() {
  const me = useMeQuery();
  const hasSession = me.isSuccess;

  return (
    <div className="min-h-dvh bg-canvas text-ink">
      <a href="#main" className="sr-only z-50 rounded bg-signal px-3 py-2 font-semibold text-navy-900 focus:not-sr-only focus:fixed focus:top-2 focus:left-2">
        Skip to content
      </a>
      <header className="on-dark bg-navy-900">
        <div className="hazard-stripe h-1.5" aria-hidden />
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-5">
          <Logo dark />
          {hasSession ? (
            <LinkButton to="/app" variant="primary" size="sm">
              Open your workspace
            </LinkButton>
          ) : null}
        </div>
      </header>

      <main id="main">
        {/* Hero */}
        <section className="on-dark bg-navy-900 text-white">
          <div className="mx-auto grid max-w-6xl gap-10 px-5 pt-10 pb-16 lg:grid-cols-[1fr_1.15fr] lg:items-center lg:pt-14 lg:pb-20">
            <div>
              <p className="text-[13px] font-semibold tracking-wide text-signal uppercase">Construction HSE</p>
              <h1 className="mt-3 text-[34px] leading-[1.1] font-bold tracking-tight sm:text-[44px]">Every safety finding, followed through to verified closure.</h1>
              <p className="mt-5 max-w-xl text-[17px] leading-relaxed text-navy-200">
                Hazard reports, inspections, incidents and corrective actions in one place, so a near miss on Monday doesn't become an injury on Friday.
              </p>
              <div className="mt-8">
                {hasSession ? (
                  <LinkButton to="/app" variant="primary" size="lg">
                    Continue your demo
                  </LinkButton>
                ) : (
                  <StartDemoButton className="text-navy-200" />
                )}
                <p className="mt-2 text-[13px] text-navy-300">No sign-up. A private workspace with fictional data, ready in seconds.</p>
              </div>
            </div>
            <figure className="relative">
              <img
                src="/preview/overview-desktop.png"
                alt="SafeSite overview: open hazards, overdue actions, verified closure rate and weekly incident trends for three construction sites"
                width={1440}
                height={900}
                className="w-full rounded-lg border border-navy-700 shadow-pop"
              />
              <img
                src="/preview/report-phone.png"
                alt="Reporting a hazard on a phone"
                width={390}
                height={844}
                className="absolute -bottom-8 -left-4 hidden w-[24%] rounded-xl border-4 border-navy-950 shadow-pop sm:block"
              />
            </figure>
          </div>
        </section>

        {/* Problem */}
        <section className="mx-auto max-w-6xl px-5 pt-16 pb-6 lg:pt-20">
          <div className="grid grid-cols-1 gap-8 lg:grid-cols-[1fr_1.4fr]">
            <h2 className="text-2xl font-semibold tracking-tight">Spreadsheets record the problem. Nobody owns the fix.</h2>
            <div className="space-y-3 text-[15px] leading-relaxed text-muted">
              <p>
                On most sites, hazards live in paper forms, inspection checklists in one spreadsheet and incidents in another. Findings get written down, then lost between shifts.
              </p>
              <p>
                SafeSite links each finding to an owner, a due date and an independent check, and keeps a history nobody can quietly rewrite.
              </p>
            </div>
          </div>
        </section>

        {/* Loop */}
        <section aria-labelledby="loop-title" className="mx-auto max-w-6xl px-5 py-12">
          <h2 id="loop-title" className="sr-only">
            How it works
          </h2>
          <ol className="relative grid gap-6 md:grid-cols-5 md:gap-4">
            <span aria-hidden className="absolute top-5 right-[10%] left-[10%] hidden h-px bg-line-strong md:block" />
            {LOOP.map((step, i) => (
              <li key={step.title} className="relative flex gap-4 md:flex-col md:gap-3">
                <span className="relative z-10 flex size-10 shrink-0 items-center justify-center rounded-full border border-line-strong bg-surface">
                  <step.icon className="size-[18px] text-navy-900" aria-hidden />
                </span>
                <div>
                  <p className="text-[15px] font-semibold">
                    <span className="mr-1.5 font-mono text-xs text-muted">0{i + 1}</span>
                    {step.title}
                  </p>
                  <p className="mt-1 text-[13.5px] leading-relaxed text-muted">{step.text}</p>
                </div>
              </li>
            ))}
          </ol>
        </section>

        {/* Roles */}
        <section className="border-y border-line bg-surface">
          <div className="mx-auto grid max-w-6xl gap-px px-5 py-12 sm:grid-cols-2 lg:grid-cols-4">
            {[
              ["Workers", "Report in seconds and see the actions assigned to them."],
              ["Supervisors", "Triage, rate risk and assign work for their sites."],
              ["HSE coordinators", "Review high risk, verify fixes and close records."],
              ["Administrators", "Manage sites, people and inspection templates."],
            ].map(([role, text]) => (
              <div key={role} className="py-3 sm:pr-6">
                <p className="text-[14px] font-semibold">{role}</p>
                <p className="mt-1 text-[13.5px] text-muted">{text}</p>
              </div>
            ))}
          </div>
        </section>

        {/* Call to action */}
        <section className="mx-auto max-w-6xl px-5 py-16 text-center">
          <h2 className="text-2xl font-semibold tracking-tight">Walk a hazard from report to closure.</h2>
          <p className="mx-auto mt-2 max-w-lg text-[15px] text-muted">Switch between eight fictional personas to see each role. An optional guided demo shows the way.</p>
          <div className="mt-7 flex justify-center">
            {hasSession ? (
              <LinkButton to="/app" variant="primary" size="lg">
                Continue your demo
              </LinkButton>
            ) : (
              <StartDemoButton />
            )}
          </div>
        </section>
      </main>

      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-6xl flex-col gap-2 px-5 py-6 text-[12.5px] text-muted sm:flex-row sm:items-center sm:justify-between">
          <p>
            <span className="font-semibold text-ink">SafeSite</span> · All data is synthetic. Not an emergency reporting or regulatory compliance system.
          </p>
          <p>In an emergency, call your local emergency number.</p>
        </div>
      </footer>
    </div>
  );
}
