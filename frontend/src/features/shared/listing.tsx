import clsx from "clsx";
import { Search, SlidersHorizontal, X } from "lucide-react";
import { useEffect, useId, useState, type ReactNode } from "react";
import { useSearchParams } from "react-router";

import { useSiteFilter } from "@/app/session";
import { Input, Select } from "@/components/ui";

/** List filters live in the URL so views can be bookmarked and shared within a session. */
export function useListState(defaults: Record<string, string> = {}) {
  const [params, setParams] = useSearchParams();
  const { siteId } = useSiteFilter();
  const get = (key: string) => params.get(key) ?? defaults[key] ?? "";
  const set = (patch: Record<string, string | null>) => {
    const next = new URLSearchParams(params);
    for (const [k, v] of Object.entries(patch)) {
      if (v === null || v === "" || v === defaults[k]) next.delete(k);
      else next.set(k, v);
    }
    if (!("page" in patch)) next.delete("page");
    setParams(next, { replace: true });
  };
  const page = Number(get("page") || 1);
  const query = (keys: string[]) => {
    const out: Record<string, string | number> = { page, page_size: 25 };
    if (siteId) out.site_id = siteId;
    for (const k of keys) {
      const v = get(k);
      if (v) out[k] = v;
    }
    return out;
  };
  return { get, set, page, query, params };
}

export function SearchBox({ value, onChange, placeholder }: { value: string; onChange: (v: string) => void; placeholder: string }) {
  const [draft, setDraft] = useState(value);
  const [synced, setSynced] = useState(value);
  const id = useId();
  if (value !== synced) {
    // The URL changed underneath us (e.g. "Clear filters"): adopt it.
    setSynced(value);
    setDraft(value);
  }
  useEffect(() => {
    const t = window.setTimeout(() => {
      if (draft !== value) onChange(draft);
    }, 300);
    return () => window.clearTimeout(t);
  }, [draft]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className="relative w-full sm:w-64">
      <label htmlFor={id} className="sr-only">
        {placeholder}
      </label>
      <Search className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-subtle" aria-hidden />
      <Input id={id} type="search" value={draft} onChange={(e) => setDraft(e.target.value)} placeholder={placeholder} className="pl-8" />
    </div>
  );
}

export function FilterSelect({ label, value, onChange, options, allLabel = "All" }: { label: string; value: string; onChange: (v: string) => void; options: [string, string][]; allLabel?: string }) {
  const id = useId();
  return (
    <div className="w-full sm:w-auto">
      <label htmlFor={id} className="sr-only">
        {label}
      </label>
      <Select id={id} value={value} onChange={(e) => onChange(e.target.value)} className="sm:w-44">
        <option value="">
          {label}: {allLabel}
        </option>
        {options.map(([v, text]) => (
          <option key={v} value={v}>
            {label}: {text}
          </option>
        ))}
      </Select>
    </div>
  );
}

/** Segmented status tabs ("Open", "All", …). */
export function Segments({ value, onChange, options, label }: { value: string; onChange: (v: string) => void; options: [string, string][]; label: string }) {
  return (
    <div role="group" aria-label={label} className="inline-flex shrink-0 rounded-md border border-line-strong bg-surface p-0.5">
      {options.map(([v, text]) => (
        <button
          key={v || "all"}
          type="button"
          aria-pressed={value === v}
          onClick={() => onChange(v)}
          className={clsx("h-8 rounded-[5px] px-3 text-[13px] font-medium whitespace-nowrap", value === v ? "bg-navy-900 text-white" : "text-muted hover:text-ink")}
        >
          {text}
        </button>
      ))}
    </div>
  );
}

/** Filter bar. On phones, secondary filters (`more`) fold behind a toggle. */
export function Toolbar({ children, more, onClear, active }: { children: ReactNode; more?: ReactNode; onClear?: () => void; active?: boolean }) {
  const [open, setOpen] = useState(false);
  const panel = useId();
  return (
    <div className="flex flex-col gap-2 border-b border-line p-3 sm:flex-row sm:flex-wrap sm:items-center">
      {children}
      {more ? (
        <>
          <button
            type="button"
            aria-expanded={open}
            aria-controls={panel}
            onClick={() => setOpen((v) => !v)}
            className="inline-flex h-9 items-center gap-1.5 self-start rounded-md border border-line-strong bg-surface px-3 text-[13px] font-medium text-ink sm:hidden"
          >
            <SlidersHorizontal className="size-4" aria-hidden /> Filters{active ? " · on" : ""}
          </button>
          <div id={panel} className={clsx("flex-col gap-2 sm:flex sm:flex-row sm:flex-wrap sm:items-center", open ? "flex" : "hidden")}>
            {more}
          </div>
        </>
      ) : null}
      {active && onClear ? (
        <button type="button" onClick={onClear} className="inline-flex items-center gap-1 self-start rounded px-1.5 py-1 text-[13px] text-muted hover:text-ink sm:self-auto">
          <X className="size-3.5" aria-hidden /> Clear filters
        </button>
      ) : null}
    </div>
  );
}
