import clsx from "clsx";
import { ArrowRight } from "lucide-react";
import { useNavigate } from "react-router";

import { useStartDemo } from "@/app/session";
import { Button, InlineError } from "@/components/ui";

/**
 * Starts a private demo workspace and opens it.
 * With `withStatus={false}` (compact places such as the landing nav), the cold-start and
 * error messages float below the button instead of taking up layout space.
 */
export function StartDemoButton({
  className,
  label = "Try the demo",
  size = "lg",
  withStatus = true,
}: {
  className?: string;
  label?: string;
  size?: "sm" | "md" | "lg";
  withStatus?: boolean;
}) {
  const start = useStartDemo();
  const navigate = useNavigate();
  const message = start.waking ? (
    <p className="text-inherit opacity-80">Waking up the demo server. Free hosting sleeps when idle, so the first visit can take up to a minute.</p>
  ) : start.isError ? (
    <InlineError message={start.error instanceof Error ? start.error.message : "Couldn't start the demo."} />
  ) : null;
  return (
    <div className={clsx(className, !withStatus && "relative")}>
      <Button
        variant="primary"
        size={size}
        className={withStatus ? "w-full sm:w-auto" : undefined}
        loading={start.isPending}
        onClick={() => start.mutate(undefined, { onSuccess: () => navigate("/app") })}
        data-testid="start-demo"
      >
        {label} <ArrowRight className="size-4" aria-hidden />
      </Button>
      <div
        aria-live="polite"
        className={
          withStatus
            ? "mt-3 text-[13px]"
            : clsx("absolute top-full right-0 z-10 mt-2 w-72 text-[13px] text-ink", message && "rounded-md border border-line bg-surface p-3 shadow-pop")
        }
      >
        {message}
      </div>
    </div>
  );
}
