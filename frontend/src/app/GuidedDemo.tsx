import clsx from "clsx";
import { Check, ChevronLeft, ChevronRight, X } from "lucide-react";
import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";
import { Link } from "react-router";

import { useMe, useSwitchPersona } from "@/app/session";
import { useToast } from "@/app/toast";
import { Button } from "@/components/ui";

type Step = { title: string; persona: string; body: string; link?: { to: string; text: string } };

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

type Guide = { open: boolean; setOpen: (v: boolean) => void; step: number; total: number; setStep: (n: number) => void };
const GuideContext = createContext<Guide>({ open: false, setOpen: () => undefined, step: 0, total: GUIDE_STEPS.length, setStep: () => undefined });

export function GuideProvider({ children }: { children: ReactNode }) {
  const [open, setOpenState] = useState(false);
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
    [step, setStep],
  );
  const value = useMemo(() => ({ open, setOpen, step, total: GUIDE_STEPS.length, setStep }), [open, setOpen, step, setStep]);
  return <GuideContext.Provider value={value}>{children}</GuideContext.Provider>;
}

export function useGuide() {
  return useContext(GuideContext);
}

export function GuidedDemo() {
  const { open, setOpen, step, setStep, total } = useGuide();
  const me = useMe();
  const switcher = useSwitchPersona();
  const toast = useToast();
  if (!open) return null;
  const index = Math.min(Math.max(step, 1), total) - 1;
  const current = GUIDE_STEPS[index]!;
  const persona = me.personas.find((p) => p.display_name === current.persona);
  const isPersona = me.user.display_name === current.persona;

  return (
    <section
      aria-label="Guided demo"
      className="no-print fixed inset-x-3 bottom-20 z-30 rounded-lg border border-line bg-surface shadow-pop md:inset-x-auto md:right-6 md:bottom-6 md:w-[360px]"
    >
      <div className="flex items-center justify-between border-b border-line px-4 py-2.5">
        <p className="text-xs font-semibold tracking-wide text-muted uppercase">
          Guided demo · <span className="font-mono">{index + 1}/{total}</span>
        </p>
        <button type="button" onClick={() => setOpen(false)} className="-mr-1 rounded p-1 text-muted hover:bg-hover hover:text-ink" aria-label="Close guided demo">
          <X className="size-4" aria-hidden />
        </button>
      </div>
      <div className="px-4 py-3">
        <ol className="mb-3 flex gap-1" aria-hidden>
          {GUIDE_STEPS.map((_, i) => (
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
          {current.link ? (
            <Link to={current.link.to} className="text-[13px] font-medium text-link underline-offset-2 hover:underline">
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
            onClick={() => {
              setStep(0);
              setOpen(false);
            }}
          >
            Finish
          </Button>
        )}
      </div>
    </section>
  );
}
