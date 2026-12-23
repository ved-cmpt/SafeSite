import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import type { ReactElement } from "react";
import { MemoryRouter } from "react-router";

import { MeProvider, SiteFilterProvider } from "@/app/session";
import { ToastProvider } from "@/app/toast";
import type { Me } from "@/lib/types";

export const ME: Me = {
  user: { id: "u-sup", display_name: "Elena Sorensen", job_title: "Site supervisor", role: "supervisor", role_label: "Supervisor" },
  workspace: { id: "ws-1", name: "Test workspace", timezone: "America/Edmonton", is_demo: true, expires_at: null, idle_timeout_seconds: 7200, records_created: 0, record_quota: 100 },
  sites: [
    { id: "s-1", code: "RSO", name: "Riverstone Office Build", status: "active" },
    { id: "s-2", code: "HLF", name: "Harbour Lane Fit-out", status: "archived" },
  ],
  personas: [],
  unread_notifications: 0,
  permissions: {
    report: true,
    triage: true,
    assess: true,
    assign_actions: true,
    verify_actions: false,
    close_records: false,
    inspections: true,
    schedule_inspections: true,
    manage_templates: false,
    analytics: true,
    manage_sites: false,
    manage_users: false,
    export: true,
    save_findings: true,
  },
  walkthrough: { start_inspection_id: "ins-start", start_action_id: "act-start", example_inspection_id: "ins-example" },
};

export function renderApp(ui: ReactElement, { me = ME, route = "/" }: { me?: Me; route?: string } = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ToastProvider>
        <MemoryRouter initialEntries={[route]}>
          <MeProvider me={me}>
            <SiteFilterProvider workspaceId={me.workspace.id}>{ui}</SiteFilterProvider>
          </MeProvider>
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

export function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}
