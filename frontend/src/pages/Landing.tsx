import { FinalCta, Footer } from "@/pages/landing/Closing";
import { Faq } from "@/pages/landing/Faq";
import { Features } from "@/pages/landing/Features";
import { BuiltFor, Hero } from "@/pages/landing/Hero";
import { HowItWorks } from "@/pages/landing/HowItWorks";
import { Nav } from "@/pages/landing/Nav";
import { ProblemSolution } from "@/pages/landing/ProblemSolution";
import { Roles } from "@/pages/landing/Roles";
import { Spotlight } from "@/pages/landing/Spotlight";

/** Public landing page at "/". Sections, tokens and layout rules: docs/design.md, "Landing page". */
export function Landing() {
  return (
    <div id="top" className="lp-root min-h-dvh bg-surface text-ink">
      <a href="#main" className="sr-only z-50 rounded bg-signal px-3 py-2 font-semibold text-navy-900 focus:not-sr-only focus:fixed focus:top-2 focus:left-2">
        Skip to content
      </a>
      <Nav />
      <main id="main" tabIndex={-1} className="focus:outline-none">
        <Hero />
        <BuiltFor />
        <ProblemSolution />
        <Features />
        <HowItWorks />
        <Spotlight />
        <Roles />
        <Faq />
        <FinalCta />
      </main>
      <Footer />
    </div>
  );
}
