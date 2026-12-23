import { buttonClass } from "@/components/ui";

import { BrowserFrame, DemoCta, PhoneFrame, Shot, TourLinks } from "./primitives";

export function Hero() {
  return (
    <section aria-labelledby="hero-title" className="on-dark relative bg-navy-900 pt-16 text-white">
      {/* The product frame straddles the navy hero and the white strip below it. */}
      <div aria-hidden className="absolute inset-x-0 bottom-0 h-24 bg-surface sm:h-40 lg:h-56" />

      <div className="lp-container relative">
        <div className="grid grid-cols-1 pt-12 lg:grid-cols-12 lg:pt-20">
          <div className="lg:col-span-9 xl:col-span-8">
            <p className="inline-flex items-center gap-2 rounded-full border border-white/15 py-1 pr-3 pl-1 text-navy-200">
              <span aria-hidden className="hazard-stripe h-4 w-6 rounded-full" />
              <span className="lp-label">Construction safety · HSE</span>
            </p>
            <h1 id="hero-title" className="lp-display mt-6 text-white">
              Every safety finding, followed through to verified closure.
            </h1>
            <p className="lp-lead mt-6 max-w-[620px] text-navy-200">
              SafeSite puts hazard reports, incidents, inspections and corrective actions in one register. Every finding gets an owner, a due date and an independent
              check before it can close.
            </p>
            <div className="mt-8 flex flex-col gap-4 sm:flex-row sm:items-start">
              <DemoCta onDark />
              <a href="#how-it-works" className={buttonClass("secondary", "lg", "border-white/20 bg-transparent text-white hover:bg-white/10")}>
                See how it works
              </a>
            </div>
            <p className="lp-small mt-4 text-navy-300">No sign-up. A private workspace with fictional data, ready in seconds.</p>
            <TourLinks className="mt-2" />
          </div>
        </div>

        {/* Browser frame on the grid; the phone sits off its bottom-right corner, over the page gutter only. */}
        <div className="relative mt-12 pb-12 lg:mt-16 lg:pb-16">
          <div className="sm:mr-[146px] lg:mr-[204px]">
            <BrowserFrame url="safesite.app/dashboard" className="border-white/10">
              <Shot
                name="hero-dashboard"
                priority
                sizes="(min-width: 1200px) 932px, (min-width: 1024px) calc(100vw - 268px), (min-width: 640px) calc(100vw - 192px), calc(100vw - 32px)"
                alt="SafeSite overview for an HSE coordinator: open hazards, overdue actions, verified closure rate and inspection pass rate, above charts of weekly incidents, risk distribution, hazard categories and open action age."
              />
            </BrowserFrame>
          </div>
          <PhoneFrame className="absolute right-0 bottom-0 hidden w-[152px] sm:block lg:w-[216px]">
            <Shot name="hero-phone" sizes="(min-width: 1024px) 204px, 140px" alt="Reporting a hazard on a phone: what was seen, the site, the category and a description, with a Submit report button." />
          </PhoneFrame>
        </div>
      </div>
    </section>
  );
}

const AUDIENCES = ["General contractors", "Site supervisors", "HSE teams", "Renovation crews"];

export function BuiltFor() {
  return (
    <section aria-labelledby="built-for" className="border-b border-line bg-surface">
      <div className="lp-container flex flex-col gap-4 pt-4 pb-12 sm:flex-row sm:items-center sm:gap-6 lg:pb-16">
        <h2 id="built-for" className="lp-label shrink-0 text-muted">
          Built for
        </h2>
        <ul className="flex flex-wrap gap-2">
          {AUDIENCES.map((a) => (
            <li key={a} className="lp-small rounded-full border border-line-strong px-4 py-1 font-medium text-ink">
              {a}
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
