import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { api, isApiError, setUnauthorizedHandler, startDemoSession } from "@/lib/api";
import { setTimeZone } from "@/lib/format";
import type { Me } from "@/lib/types";

export const ME_KEY = ["me"] as const;

export function useMeQuery({ enabled = true }: { enabled?: boolean } = {}) {
  return useQuery({
    queryKey: ME_KEY,
    enabled,
    queryFn: () => api<Me>("/me"),
    retry: (count, err) => !(isApiError(err) && err.status === 401) && count < 2,
    staleTime: 30_000,
    refetchInterval: 60_000,
  });
}

/** The signed-in demo persona. Only used beneath the authenticated app shell. */
const MeContext = createContext<Me | null>(null);

export function MeProvider({ me, children }: { me: Me; children: ReactNode }) {
  useEffect(() => setTimeZone(me.workspace.timezone), [me.workspace.timezone]);
  return <MeContext.Provider value={me}>{children}</MeContext.Provider>;
}

export function useMe(): Me {
  const me = useContext(MeContext);
  if (!me) throw new Error("useMe outside the app shell");
  return me;
}

export function useStartDemo() {
  const qc = useQueryClient();
  const [waking, setWaking] = useState(false);
  const mutation = useMutation({
    mutationFn: () => startDemoSession<Me>(() => setWaking(true)),
    onSuccess: (me) => {
      qc.clear();
      qc.setQueryData(ME_KEY, me);
    },
    onSettled: () => setWaking(false),
  });
  return { ...mutation, waking };
}

export function useSwitchPersona() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (userId: string) => api<Me>("/demo/persona", { method: "POST", body: { user_id: userId } }),
    onSuccess: async (me) => {
      qc.setQueryData(ME_KEY, me);
      await qc.invalidateQueries({ predicate: (q) => q.queryKey[0] !== "me" });
    },
  });
}

export function useResetDemo() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api<Me>("/demo/reset", { method: "POST", body: { confirm: true } }),
    onSuccess: (me) => {
      qc.clear();
      qc.setQueryData(ME_KEY, me);
    },
  });
}

export function useSessionExpiryHandler() {
  const qc = useQueryClient();
  useEffect(() => {
    setUnauthorizedHandler(() => {
      qc.setQueryData(ME_KEY, undefined);
      void qc.invalidateQueries({ queryKey: ME_KEY });
    });
    return () => setUnauthorizedHandler(null);
  }, [qc]);
}

// ---------------------------------------------------------------- site filter

type SiteFilter = { siteId: string; setSiteId: (id: string) => void };
const SiteFilterContext = createContext<SiteFilter>({ siteId: "", setSiteId: () => undefined });

export function SiteFilterProvider({ workspaceId, children }: { workspaceId: string; children: ReactNode }) {
  const storageKey = `safesite.site.${workspaceId}`;
  const [siteId, setState] = useState(() => sessionStorage.getItem(storageKey) ?? "");
  const setSiteId = useCallback(
    (id: string) => {
      setState(id);
      if (id) sessionStorage.setItem(storageKey, id);
      else sessionStorage.removeItem(storageKey);
    },
    [storageKey],
  );
  const value = useMemo(() => ({ siteId, setSiteId }), [siteId, setSiteId]);
  return <SiteFilterContext.Provider value={value}>{children}</SiteFilterContext.Provider>;
}

export function useSiteFilter() {
  return useContext(SiteFilterContext);
}
