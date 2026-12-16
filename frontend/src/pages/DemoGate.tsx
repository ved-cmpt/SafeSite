import { Link } from "react-router";

import { StartDemoButton } from "@/pages/StartDemoButton";
import { Logo } from "@/components/Logo";

/** Shown inside /app when there is no demo session (new visit or expired). */
export function DemoGate() {
  return (
    <div className="flex min-h-dvh flex-col bg-canvas">
      <div className="hazard-stripe h-1.5" aria-hidden />
      <main id="main" className="flex flex-1 items-center justify-center px-4">
        <div className="w-full max-w-md rounded-lg border border-line bg-surface p-7 shadow-card">
          <Logo />
          <h1 className="mt-6 text-xl font-semibold text-ink">Start a demo workspace</h1>
          <p className="mt-2 text-[14px] text-muted">
            You get a private copy of fictional sample data. It expires after two hours without activity. Your changes never reach other visitors.
          </p>
          <StartDemoButton className="mt-6 w-full" />
          <p className="mt-4 text-center text-[13px]">
            <Link to="/" className="text-link hover:underline">
              What is SafeSite?
            </Link>
          </p>
        </div>
      </main>
    </div>
  );
}
