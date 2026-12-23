import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { lazy, Suspense, type ReactNode } from "react";
import { createBrowserRouter, Navigate, RouterProvider } from "react-router";

import { ToastProvider } from "@/app/toast";
import { Spinner } from "@/components/ui";
import { isApiError } from "@/lib/api";
import { Landing } from "@/pages/Landing";
import { NotFound } from "@/pages/NotFound";

// The landing page is the entry for most visitors; the app shell loads only once they open /app.
const AppRoot = lazy(() => import("@/app/AppRoot").then((m) => ({ default: m.AppRoot })));
const Overview = lazy(() => import("@/pages/Overview"));
const HazardList = lazy(() => import("@/features/hazards/HazardList"));
const HazardNew = lazy(() => import("@/features/hazards/HazardNew"));
const HazardDetail = lazy(() => import("@/features/hazards/HazardDetail"));
const IncidentList = lazy(() => import("@/features/incidents/IncidentList"));
const IncidentNew = lazy(() => import("@/features/incidents/IncidentNew"));
const IncidentDetail = lazy(() => import("@/features/incidents/IncidentDetail"));
const InspectionList = lazy(() => import("@/features/inspections/InspectionList"));
const InspectionDetail = lazy(() => import("@/features/inspections/InspectionDetail"));
const Templates = lazy(() => import("@/features/inspections/Templates"));
const ActionList = lazy(() => import("@/features/actions/ActionList"));
const ActionDetail = lazy(() => import("@/features/actions/ActionDetail"));
const Notifications = lazy(() => import("@/pages/Notifications"));
const Reports = lazy(() => import("@/pages/Reports"));
const Research = lazy(() => import("@/pages/Research"));
const FindingList = lazy(() => import("@/features/findings/FindingList"));
const FindingDetail = lazy(() => import("@/features/findings/FindingDetail"));
const Documents = lazy(() => import("@/pages/Documents"));
const PrintRecord = lazy(() => import("@/pages/PrintRecord"));
const Sites = lazy(() => import("@/pages/Sites"));
const People = lazy(() => import("@/pages/People"));

function page(node: ReactNode) {
  return <Suspense fallback={<Spinner />}>{node}</Suspense>;
}

const router = createBrowserRouter([
  { path: "/", element: <Landing /> },
  {
    path: "/app",
    element: page(<AppRoot />),
    children: [
      { index: true, element: page(<Overview />) },
      { path: "dashboard", element: <Navigate to="/app" replace /> },
      { path: "hazards", element: page(<HazardList />) },
      { path: "hazards/new", element: page(<HazardNew />) },
      { path: "hazards/:id", element: page(<HazardDetail />) },
      { path: "incidents", element: page(<IncidentList />) },
      { path: "incidents/new", element: page(<IncidentNew />) },
      { path: "incidents/:id", element: page(<IncidentDetail />) },
      { path: "inspections", element: page(<InspectionList />) },
      { path: "inspections/:id", element: page(<InspectionDetail />) },
      { path: "templates", element: page(<Templates />) },
      { path: "actions", element: page(<ActionList />) },
      { path: "actions/:id", element: page(<ActionDetail />) },
      { path: "notifications", element: page(<Notifications />) },
      { path: "reports", element: page(<Reports />) },
      { path: "research", element: page(<Research />) },
      { path: "findings", element: page(<FindingList />) },
      { path: "findings/:id", element: page(<FindingDetail />) },
      { path: "documents", element: page(<Documents />) },
      { path: "sites", element: page(<Sites />) },
      { path: "users", element: page(<People />) },
      { path: "*", element: <NotFound inApp /> },
    ],
  },
  { path: "/print/:type/:id", element: page(<AppRoot bare />), children: [{ index: true, element: page(<PrintRecord />) }] },
  { path: "*", element: <NotFound /> },
]);

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      refetchOnWindowFocus: true,
      retry: (count, err) => !(isApiError(err) && [400, 401, 403, 404, 422].includes(err.status)) && count < 2,
    },
  },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <RouterProvider router={router} />
      </ToastProvider>
    </QueryClientProvider>
  );
}
