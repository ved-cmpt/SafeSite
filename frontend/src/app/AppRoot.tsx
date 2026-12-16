import { Outlet } from "react-router";

import { AppShell } from "@/app/AppShell";
import { GuideProvider } from "@/app/GuidedDemo";
import { MeProvider, SiteFilterProvider, useMeQuery, useSessionExpiryHandler } from "@/app/session";
import { ErrorState, Spinner } from "@/components/ui";
import { isApiError } from "@/lib/api";
import { DemoGate } from "@/pages/DemoGate";

/** Loads the demo session; without one, offers to start a fresh workspace. */
export function AppRoot({ bare }: { bare?: boolean }) {
  useSessionExpiryHandler();
  const me = useMeQuery();

  if (me.isPending) {
    return (
      <div className="flex min-h-dvh items-center justify-center">
        <Spinner label="Loading your workspace" />
      </div>
    );
  }
  if (me.isError && isApiError(me.error) && me.error.status === 401) return <DemoGate />;
  if (me.isError || !me.data) {
    return (
      <div className="flex min-h-dvh items-center justify-center">
        <ErrorState error={me.error} onRetry={() => void me.refetch()} />
      </div>
    );
  }
  return (
    <MeProvider me={me.data}>
      <SiteFilterProvider workspaceId={me.data.workspace.id}>
        <GuideProvider>{bare ? <Outlet /> : <AppShell />}</GuideProvider>
      </SiteFilterProvider>
    </MeProvider>
  );
}
