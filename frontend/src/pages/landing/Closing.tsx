import { Link } from "react-router";

import { LogoMark } from "@/components/Logo";
import { buttonClass } from "@/components/ui";

import { DemoCta, DOCS_URL, GITHUB_URL, GitHubIcon } from "./primitives";

export function FinalCta() {
  return (
    <section aria-labelledby="cta-title" className="on-dark bg-navy-900 text-white">
      <div className="lp-container grid grid-cols-1 gap-8 py-16 lg:grid-cols-12 lg:items-end lg:py-24">
        <div className="lg:col-span-7">
          <h2 id="cta-title" className="lp-h2 text-white">
            Every safety finding, followed through to verified closure.
          </h2>
          <p className="lp-lead mt-4 text-navy-200">Pick a persona and walk a hazard from report to close. It takes about five minutes.</p>
        </div>
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start lg:col-span-5 lg:justify-end">
          <DemoCta onDark />
          <a href={GITHUB_URL} className={buttonClass("secondary", "lg", "border-white/20 bg-transparent text-white hover:bg-white/10")}>
            <GitHubIcon />
            View on GitHub
          </a>
        </div>
      </div>
    </section>
  );
}

type FooterLink = { label: string; to: string } | { label: string; href: string };

const GROUPS: { title: string; links: FooterLink[] }[] = [
  {
    title: "Product",
    links: [
      { label: "Demo", to: "/app" },
      { label: "How it works", href: "#how-it-works" },
      { label: "FAQ", href: "#faq" },
    ],
  },
  {
    title: "Resources",
    links: [
      { label: "GitHub", href: GITHUB_URL },
      { label: "Docs", href: DOCS_URL },
    ],
  },
];

export function Footer() {
  const linkClass = "lp-small text-muted hover:text-ink hover:underline underline-offset-2";
  return (
    <footer className="border-t border-line bg-surface">
      <div className="lp-container grid grid-cols-2 gap-8 py-12 lg:grid-cols-12">
        <div className="col-span-2 lg:col-span-6">
          <span className="inline-flex items-center gap-2">
            <LogoMark className="size-6" />
            <span className="text-[16px] font-bold tracking-tight text-navy-900">SafeSite</span>
          </span>
          <p className="lp-small mt-4 max-w-xs text-muted">Hazards, incidents, inspections and corrective actions, in one place.</p>
        </div>
        {GROUPS.map((g) => (
          <nav key={g.title} aria-labelledby={`footer-${g.title}`} className="lg:col-span-3">
            <h2 id={`footer-${g.title}`} className="lp-label text-ink">
              {g.title}
            </h2>
            <ul className="mt-4 space-y-2">
              {g.links.map((l) => (
                <li key={l.label}>
                  {"to" in l ? (
                    <Link to={l.to} className={linkClass}>
                      {l.label}
                    </Link>
                  ) : (
                    <a href={l.href} className={linkClass}>
                      {l.label}
                    </a>
                  )}
                </li>
              ))}
            </ul>
          </nav>
        ))}
      </div>
      <div className="border-t border-line">
        <p className="lp-container lp-small py-6 text-muted">
          All data is synthetic. SafeSite is not an emergency reporting or regulatory compliance system; in an emergency, call your local emergency number.
        </p>
      </div>
    </footer>
  );
}
