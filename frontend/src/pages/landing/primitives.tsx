import clsx from "clsx";
import { Check, Lock } from "lucide-react";
import type { ReactNode } from "react";
import { useNavigate } from "react-router";

import { useMeQuery, useStartDemo } from "@/app/session";
import { LinkButton } from "@/components/ui";
import { readCookie } from "@/lib/api";
import { StartDemoButton } from "@/pages/StartDemoButton";

import SHOTS from "./shots.json";

export const GITHUB_URL = "https://github.com/ved-cmpt/SafeSite";
export const DOCS_URL = "https://github.com/ved-cmpt/SafeSite/tree/main/docs";

export type ShotName = keyof typeof SHOTS;
type Entry = { width: number; height: number; half: boolean; marks?: Record<string, { x: number; y: number; w: number; h: number }> };

export function shot(name: ShotName): Entry {
  return SHOTS[name] as Entry;
}

/**
 * A real product screenshot, captured at 2x by e2e/tests/screenshots.spec.ts.
 * AVIF with a WebP fallback; width and height come from the capture so the space is
 * reserved before the image loads.
 */
export function Shot({
  name,
  alt,
  sizes,
  priority,
  fill,
  className,
}: {
  name: ShotName;
  alt: string;
  sizes: string;
  priority?: boolean;
  /** Fit inside the nearest positioned box (object-contain) instead of taking the full width. */
  fill?: boolean;
  className?: string;
}) {
  const s = shot(name);
  const set = (ext: string) => (s.half ? `/landing/${name}-half.${ext} ${s.width / 2}w, /landing/${name}.${ext} ${s.width}w` : `/landing/${name}.${ext} ${s.width}w`);
  return (
    <picture>
      <source type="image/avif" srcSet={set("avif")} sizes={sizes} />
      <source type="image/webp" srcSet={set("webp")} sizes={sizes} />
      <img
        src={`/landing/${name}.webp`}
        width={s.width}
        height={s.height}
        alt={alt}
        loading={priority ? "eager" : "lazy"}
        fetchPriority={priority ? "high" : undefined}
        decoding="async"
        className={clsx(fill ? "absolute inset-0 size-full object-contain" : "block h-auto w-full", className)}
      />
    </picture>
  );
}

/** A minimal browser window around a screenshot. */
export function BrowserFrame({ url, children, className }: { url: string; children: ReactNode; className?: string }) {
  return (
    <div className={clsx("overflow-hidden rounded-xl border border-line-strong bg-surface shadow-pop", className)}>
      <div className="grid h-10 grid-cols-[64px_1fr_64px] items-center border-b border-line bg-canvas px-4" aria-hidden>
        <span className="flex gap-2">
          <span className="size-2.5 rounded-full bg-line-strong" />
          <span className="size-2.5 rounded-full bg-line-strong" />
          <span className="size-2.5 rounded-full bg-line-strong" />
        </span>
        <span className="mx-auto flex h-6 w-full max-w-xs items-center justify-center gap-1.5 rounded-md border border-line bg-surface px-3 font-mono text-[11px] text-muted">
          <Lock className="size-3" />
          {url}
        </span>
      </div>
      {children}
    </div>
  );
}

/** A phone outline around a 390 × 844 screenshot. */
export function PhoneFrame({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={clsx("overflow-hidden rounded-[28px] border-[6px] border-navy-950 bg-navy-950 shadow-pop", className)}>{children}</div>;
}

/** A screenshot crop on a light card. */
export function ShotCard({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={clsx("overflow-hidden rounded-lg border border-line bg-surface shadow-card", className)}>{children}</div>;
}

export function Section({ id, labelledBy, tone = "white", className, children }: { id?: string; labelledBy: string; tone?: "white" | "slate"; className?: string; children: ReactNode }) {
  return (
    <section id={id} aria-labelledby={labelledBy} tabIndex={id ? -1 : undefined} className={clsx("lp-section focus:outline-none", tone === "slate" ? "bg-canvas" : "bg-surface", className)}>
      <div className="lp-container">{children}</div>
    </section>
  );
}

/** Left-aligned section intro: label, heading and an optional lead. */
export function SectionIntro({ id, label, title, children, className }: { id: string; label: string; title: ReactNode; children?: ReactNode; className?: string }) {
  return (
    <div className={clsx("max-w-[720px]", className)}>
      <p className="lp-label text-muted">{label}</p>
      <h2 id={id} className="lp-h2 mt-4 text-navy-900">
        {title}
      </h2>
      {children ? <p className="lp-lead mt-4 text-muted">{children}</p> : null}
    </div>
  );
}

export function CheckList({ items, className }: { items: ReactNode[]; className?: string }) {
  return (
    <ul className={clsx("space-y-2", className)}>
      {items.map((item, i) => (
        <li key={i} className="flex gap-2">
          <Check className="mt-[3px] size-4 shrink-0 text-ok" aria-hidden strokeWidth={2.5} />
          <span>{item}</span>
        </li>
      ))}
    </ul>
  );
}

/**
 * The visitor's demo session, if they may have one. The readable CSRF cookie is set and cleared
 * together with the session cookie, so a first-time visitor never sends a request that fails.
 */
export function useDemoSession() {
  return useMeQuery({ enabled: readCookie("safesite_csrf") !== null });
}

/** Starts a demo workspace, or continues the visitor's existing one. */
export function DemoCta({ size = "lg", note, onDark, className }: { size?: "md" | "lg"; note?: boolean; onDark?: boolean; className?: string }) {
  const me = useDemoSession();
  if (me.isSuccess) {
    return (
      <LinkButton to="/app" variant="primary" size={size} className={className}>
        Continue your demo
      </LinkButton>
    );
  }
  return <StartDemoButton size={size} className={clsx(className, onDark ? "text-navy-200" : "text-muted")} withStatus={note} />;
}

/** Two direct entry points into the guided paths: they start (or continue) a demo and open a tour. */
export function TourLinks({ className }: { className?: string }) {
  const me = useDemoSession();
  const start = useStartDemo();
  const navigate = useNavigate();
  const open = (tour: "trends" | "inspection") => {
    const to = `/app?tour=${tour}`;
    if (me.isSuccess) navigate(to);
    else start.mutate(undefined, { onSuccess: () => navigate(to) });
  };
  const link = "inline-flex min-h-6 items-center font-medium text-white underline decoration-white/40 underline-offset-4 hover:decoration-white disabled:opacity-60";
  return (
    <p className={clsx("lp-small flex flex-wrap items-center gap-x-3 gap-y-1 text-navy-300", className)}>
      <span>Or start with a guided path:</span>
      <button type="button" className={link} disabled={start.isPending} onClick={() => open("trends")} data-testid="tour-trends">
        Analyze trends
      </button>
      <span aria-hidden>·</span>
      <button type="button" className={link} disabled={start.isPending} onClick={() => open("inspection")} data-testid="tour-inspection">
        Review an inspection
      </button>
    </p>
  );
}

export function GitHubIcon({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 16 16" className={clsx("shrink-0 fill-current", className ?? "size-4")} aria-hidden>
      <path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z" />
    </svg>
  );
}
