import { useMutation, useQueryClient } from "@tanstack/react-query";

import { useToast } from "@/app/toast";
import { api, isApiError } from "@/lib/api";

type Method = "POST" | "PATCH" | "PUT";

/**
 * A write that refreshes every cached query once the server confirms it.
 * The success toast is shown only after that confirmation.
 */
export function useWrite<TBody, TResult = unknown>(opts: {
  method?: Method;
  path: string | ((body: TBody) => string);
  success?: string | ((result: TResult) => string);
  onSuccess?: (result: TResult) => void;
  quietErrors?: boolean;
}) {
  const qc = useQueryClient();
  const toast = useToast();
  return useMutation({
    mutationFn: (body: TBody) => {
      const path = typeof opts.path === "function" ? opts.path(body) : opts.path;
      return api<TResult>(path, { method: opts.method ?? "POST", body });
    },
    onSuccess: async (result) => {
      await qc.invalidateQueries();
      if (opts.success) toast.success(typeof opts.success === "function" ? opts.success(result) : opts.success);
      opts.onSuccess?.(result);
    },
    onError: (err) => {
      if (isApiError(err) && err.code === "version_conflict") void qc.invalidateQueries();
      if (opts.quietErrors) return;
      if (isApiError(err) && Object.keys(err.fieldErrors).length > 0) return; // shown inline by the form
      toast.error(conflictMessage(err));
    },
  });
}

export function conflictMessage(err: unknown): string {
  if (isApiError(err) && err.code === "version_conflict") {
    return "Someone else changed this record. The latest version has been loaded; check it and try again.";
  }
  return err instanceof Error ? err.message : "That didn't work.";
}
