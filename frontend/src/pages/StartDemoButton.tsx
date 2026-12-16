import { ArrowRight } from "lucide-react";
import { useNavigate } from "react-router";

import { useStartDemo } from "@/app/session";
import { Button, InlineError } from "@/components/ui";

export function StartDemoButton({ className, label = "Try the demo" }: { className?: string; label?: string }) {
  const start = useStartDemo();
  const navigate = useNavigate();
  return (
    <div className={className}>
      <Button
        variant="primary"
        size="lg"
        className="w-full sm:w-auto"
        loading={start.isPending}
        onClick={() => start.mutate(undefined, { onSuccess: () => navigate("/app") })}
        data-testid="start-demo"
      >
        {label} <ArrowRight className="size-4" aria-hidden />
      </Button>
      <div aria-live="polite" className="mt-3 text-[13px]">
        {start.waking ? (
          <p className="text-inherit opacity-80">
            Waking up the demo server. Free hosting sleeps when idle, so the first visit can take up to a minute.
          </p>
        ) : null}
        {start.isError ? <InlineError message={start.error instanceof Error ? start.error.message : "Couldn't start the demo."} /> : null}
      </div>
    </div>
  );
}
