import clsx from "clsx";
import { Check, ChevronLeft, ChevronRight, X } from "lucide-react";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router";

import { useMe, useSwitchPersona } from "@/app/session";
import { useToast } from "@/app/toast";
import { Button } from "@/components/ui";
import type { Me } from "@/lib/types";

type Step = { title: string; persona: string; body: string; link?: { to: string | ((me: Me) => string | null); text: string } };

/** The hazard-to-closure journey from the product spec. Entirely optional. */
export const GUIDE_STEPS: Step[] = [
  {
    title: "Report a hazard",
    persona: "Jamie Okafor",
    body: "A carpenter spots an unguarded floor opening. Report it with site, category and what was done right away. Works well on a phone.",
    link: { to: "/app/hazards/new", text: "Open the report form" },
  },
  {
    title: "Review and rate the risk",
    persona: "Elena Sorensen",
    body: "The supervisor starts review, rates likelihood × severity on the illustrative matrix and records the control type.",
    link: { to: "/app/hazards?status=submitted", text: "Find new reports" },
  },
  {
    title: "Assign a corrective action",
    persona: "Elena Sorensen",
    body: "Require action, then add an action with an owner and a due date. The owner is notified in their inbox.",
  },
  {
    title: "Complete the action",
    persona: "Jamie Okafor",
    body: "The owner starts the action and submits it with a completion note. It now waits for independent verification.",
    link: { to: "/app/actions?mine=true", text: "Open my actions" },
  },
  {
    title: "Verify independently",
    persona: "Priya Raman",
    body: "An HSE coordinator who did not own or complete the work verifies it, or rejects it with a reason.",
    link: { to: "/app/actions?status=submitted", text: "Actions awaiting verification" },
  },
  {
    title: "Close with an audit trail",
    persona: "Priya Raman",
    body: "Mark the hazard ready for closure, then close it. The History tab shows every change with who, when and why.",
  },
  {
    title: "See the bigger picture",
    persona: "Priya Raman",
    body: "The overview shows backlog, overdue work and trends. Reports export filtered CSVs with the filters printed on top.",
    link: { to: "/app", text: "Open the overview" },
  },
];

const inspection = (key: "start_inspection_id" | "example_inspection_id") => (me: Me) => (me.walkthrough?.[key] ? `/app/inspections/${me.walkthrough[key]}` : null);
const startAction = (me: Me) => (me.walkthrough?.start_action_id ? `/app/actions/${me.walkthrough.start_action_id}` : null);

/** Trends: from an overview number to the records behind it, then to public statistics and a saved finding. */
export const TREND_STEPS: Step[] = [
  {
    title: "Start from the overview",
    persona: "Priya Raman",
    body: "The overview counts hazards and incidents for the dates and site you choose. Rates with no records show as unavailable, never 0%.",
    link: { to: "/app", text: "Open the overview" },
  },
  {
    title: "Open the records behind a number",
    persona: "Priya Raman",
    body: "Select a bar in “Hazards by category” (or a row in its table view). The list opens with the same dates, site and scope, and its total matches the bar.",
    link: { to: "/app", text: "Back to the charts" },
  },
  {
    title: "Compare with public statistics",
    persona: "Priya Raman",
    body: "Research shows published Alberta construction counts, kept apart from the demo records. Check the source, licence and quality checks before reading the numbers.",
    link: { to: "/app/research", text: "Open Research" },
  },
  {
    title: "Read the answer and its limits",
    persona: "Priya Raman",
    body: "Each share shows its denominator. There is no exposure data, so these are counts, not rates, and series from different reports are never compared as a change.",
    link: { to: "/app/research", text: "Review the answer" },
  },
  {
    title: "Save it as a finding",
    persona: "Priya Raman",
    body: "Save as finding keeps the numbers, filters and source version. It is a proposed review: it never creates hazards or actions. Reopen the evidence any time.",
    link: { to: "/app/findings", text: "Open saved findings" },
  },
];

/** Inspection: a failed item cannot be closed out until its action is independently verified. */
export const INSPECTION_STEPS: Step[] = [
  {
    title: "Open the inspection",
    persona: "Elena Sorensen",
    body: "INS-0008 has a failed item: an unmarked floor opening cover. The action to fix it is still open, so the inspection cannot be closed yet.",
    link: { to: inspection("start_inspection_id"), text: "Open INS-0008" },
  },
  {
    title: "Complete the action",
    persona: "Jamie Okafor",
    body: "As the owner, start the action and submit it with a completion note and an evidence reference.",
    link: { to: startAction, text: "Open the action" },
  },
  {
    title: "Verify or return it",
    persona: "Marcus Hale",
    body: "An HSE coordinator who did not do the work checks the evidence. Return it with a reason if it is not good enough, or verify it.",
    link: { to: startAction, text: "Open the action" },
  },
  {
    title: "Close and read the trail",
    persona: "Priya Raman",
    body: "With the action verified, close the inspection. The finding trail shows the failed item, the action, any returns and who verified it.",
    link: { to: inspection("start_inspection_id"), text: "Back to INS-0008" },
  },
  {
    title: "See a worked example",
    persona: "Priya Raman",
    body: "INS-0007 is already done: its action was returned once, fixed and verified. Compare its trail with yours.",
    link: { to: inspection("example_inspection_id"), text: "Open INS-0007" },
  },
];

export const TOURS = {
  core: { title: "Guided demo", steps: GUIDE_STEPS },
  trends: { title: "Analyze trends", steps: TREND_STEPS },
  inspection: { title: "Review an inspection", steps: INSPECTION_STEPS },
} as const;
export type TourKey = keyof typeof TOURS;
const isTour = (v: string | null): v is TourKey => v !== null && v in TOURS;

type Guide = {
  open: boolean;
  setOpen: (v: boolean) => void;
  step: number;
  total: number;
  setStep: (n: number) => void;
  tour: TourKey;
  start: (tour: TourKey) => void;
  finish: () => void;
};
const GuideContext = createContext<Guide>({ open: false, setOpen: () => undefined, step: 0, total: GUIDE_STEPS.length, setStep: () => undefined, tour: "core", start: () => undefined, finish: () => undefined });

export function GuideProvider({ children }: { children: ReactNode }) {
  // Open state survives reloads within the tab, so a tour can follow links and persona switches.
  const [open, setOpenRaw] = useState(() => sessionStorage.getItem("safesite.guide.open") === "1");
  const setOpenState = useCallback((v: boolean) => {
    setOpenRaw(v);
    sessionStorage.setItem("safesite.guide.open", v ? "1" : "0");
  }, []);
  const [tour, setTour] = useState<TourKey>(() => {
    const saved = sessionStorage.getItem("safesite.guide.tour");
    return isTour(saved) ? saved : "core";
  });
  const [step, setStepState] = useState(() => Number(sessionStorage.getItem("safesite.guide") ?? 0));
  const setStep = useCallback((n: number) => {
    setStepState(n);
    sessionStorage.setItem("safesite.guide", String(n));
  }, []);
  const setOpen = useCallback(
    (v: boolean) => {
      setOpenState(v);
      if (v && step === 0) setStep(1);
    },
    [step, setStep, setOpenState],
  );
  const start = useCallback(
    (next: TourKey) => {
      setTour(next);
      sessionStorage.setItem("safesite.guide.tour", next);
      setStep(1);
      setOpenState(true);
    },
    [setStep, setOpenState],
  );
  const finish = useCallback(() => {
    setStep(0);
    setOpenState(false);
    setTour("core");
    sessionStorage.setItem("safesite.guide.tour", "core");
  }, [setStep, setOpenState]);
  const value = useMemo(
    () => ({ open, setOpen, step, total: TOURS[tour].steps.length, setStep, tour, start, finish }),
    [open, setOpen, step, setStep, tour, start, finish],
  );
  return <GuideContext.Provider value={value}>{children}</GuideContext.Provider>;
}

export function useGuide() {
  return useContext(GuideContext);
}

export function GuidedDemo() {
  const { open, setOpen, step, setStep, total, tour, start, finish } = useGuide();
  const me = useMe();
  const switcher = useSwitchPersona();
  const toast = useToast();
  const [params, setParams] = useSearchParams();
  const requested = params.get("tour");
  useEffect(() => {
    // A link such as /app?tour=trends starts that tour once, then drops the parameter.
    if (!isTour(requested)) return;
    start(requested);
    const next = new URLSearchParams(params);
    next.delete("tour");
    setParams(next, { replace: true });
  }, [requested]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!open) return null;
  const steps = TOURS[tour].steps;
  const index = Math.min(Math.max(step, 1), total) - 1;
  const current = steps[index]!;
  const linkTo = current.link ? (typeof current.link.to === "function" ? current.link.to(me) : current.link.to) : null;
  const persona = me.personas.find((p) => p.display_name === current.persona);
  const isPersona = me.user.display_name === current.persona;

  return (
    <section
      aria-label={TOURS[tour].title}
      className="no-print fixed inset-x-3 bottom-20 z-30 rounded-lg border border-line bg-surface shadow-pop md:inset-x-auto md:right-6 md:bottom-6 md:w-[360px]"
    >
      <div className="flex items-center justify-between border-b border-line px-4 py-2.5">
        <p className="text-xs font-semibold tracking-wide text-muted uppercase">
          {TOURS[tour].title} · <span className="font-mono">{index + 1}/{total}</span>
        </p>
        <button type="button" onClick={() => setOpen(false)} className="-mr-1 rounded p-1 text-muted hover:bg-hover hover:text-ink" aria-label={`Close ${TOURS[tour].title.toLowerCase()}`}>
          <X className="size-4" aria-hidden />
        </button>
      </div>
      <div className="px-4 py-3">
        <ol className="mb-3 flex gap-1" aria-hidden>
          {steps.map((_, i) => (
            <li key={i} className={clsx("h-1 flex-1 rounded-full", i <= index ? "bg-signal" : "bg-line")} />
          ))}
        </ol>
        <h2 className="text-[15px] font-semibold text-ink">{current.title}</h2>
        <p className="mt-1 text-[13px] text-muted">{current.body}</p>
        <div className="mt-3 flex flex-wrap items-center gap-2">
          {isPersona ? (
            <span className="inline-flex items-center gap-1 text-xs font-medium text-ok">
              <Check className="size-3.5" aria-hidden /> Viewing as {current.persona}
            </span>
          ) : persona ? (
            <Button
              size="sm"
              variant="dark"
              loading={switcher.isPending}
              onClick={async () => {
                try {
                  await switcher.mutateAsync(persona.id);
                  toast.success(`Now viewing as ${persona.display_name}`);
                } catch (err) {
                  toast.error(err instanceof Error ? err.message : "Couldn't switch persona");
                }
              }}
            >
              Switch to {current.persona}
            </Button>
          ) : null}
          {current.link && linkTo ? (
            <Link to={linkTo} className="text-[13px] font-medium text-link underline-offset-2 hover:underline">
              {current.link.text}
            </Link>
          ) : null}
        </div>
      </div>
      <div className="flex items-center justify-between border-t border-line px-3 py-2">
        <Button size="sm" variant="ghost" disabled={index === 0} onClick={() => setStep(index)}>
          <ChevronLeft className="size-4" aria-hidden /> Back
        </Button>
        {index + 1 < total ? (
          <Button size="sm" onClick={() => setStep(index + 2)}>
            Next <ChevronRight className="size-4" aria-hidden />
          </Button>
        ) : (
          <Button
            size="sm"
            onClick={finish}
          >
            Finish
          </Button>
        )}
      </div>
    </section>
  );
}
