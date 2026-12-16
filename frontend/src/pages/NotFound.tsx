import { LinkButton } from "@/components/ui";

export function NotFound({ inApp }: { inApp?: boolean }) {
  return (
    <main id={inApp ? undefined : "main"} className="flex min-h-[60vh] flex-col items-center justify-center px-6 text-center">
      <p className="ref-id text-muted">404</p>
      <h1 className="mt-2 text-xl font-semibold text-ink">Page not found</h1>
      <p className="mt-2 max-w-sm text-[14px] text-muted">The page doesn't exist, or the record isn't visible to the current persona.</p>
      <LinkButton to={inApp ? "/app" : "/"} variant="dark" className="mt-6">
        {inApp ? "Back to overview" : "Go to the home page"}
      </LinkButton>
    </main>
  );
}
