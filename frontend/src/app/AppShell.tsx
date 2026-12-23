import * as Dropdown from "@radix-ui/react-dropdown-menu";
import { useQuery } from "@tanstack/react-query";
import clsx from "clsx";
import {
  AlertTriangle,
  Bell,
  BookOpen,
  Building2,
  ChevronsLeft,
  ChevronsRight,
  ChevronsUpDown,
  ClipboardCheck,
  FileCheck2,
  FileText,
  LayoutDashboard,
  LineChart,
  ListChecks,
  LogOut,
  Menu,
  Plus,
  RotateCcw,
  Search,
  Siren,
  SquareCheckBig,
  Table2,
  Users,
  X,
} from "lucide-react";
import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router";

import { GuidedDemo, TOURS, useGuide } from "@/app/GuidedDemo";
import { useMe, useResetDemo, useSiteFilter, useSwitchPersona } from "@/app/session";
import { useToast } from "@/app/toast";
import { ConfirmDialog } from "@/components/Dialog";
import { Logo, LogoMark } from "@/components/Logo";
import { Select, buttonClass } from "@/components/ui";
import { api } from "@/lib/api";
import { STATUS_LABELS, label } from "@/lib/labels";
import type { Me, SearchHit } from "@/lib/types";

type NavItem = { to: string; label: string; icon: typeof LayoutDashboard; show: (p: Me["permissions"]) => boolean };

const NAV: NavItem[] = [
  { to: "/app", label: "Overview", icon: LayoutDashboard, show: () => true },
  { to: "/app/hazards", label: "Hazards", icon: AlertTriangle, show: () => true },
  { to: "/app/incidents", label: "Incidents", icon: Siren, show: () => true },
  { to: "/app/inspections", label: "Inspections", icon: ClipboardCheck, show: (p) => p.inspections },
  { to: "/app/actions", label: "Actions", icon: SquareCheckBig, show: () => true },
  { to: "/app/reports", label: "Reports", icon: Table2, show: (p) => p.analytics },
  { to: "/app/research", label: "Research", icon: LineChart, show: (p) => p.analytics },
  { to: "/app/findings", label: "Findings", icon: FileCheck2, show: (p) => p.analytics },
  { to: "/app/documents", label: "Documents", icon: FileText, show: () => true },
  { to: "/app/templates", label: "Templates", icon: ListChecks, show: (p) => p.inspections },
  { to: "/app/sites", label: "Sites", icon: Building2, show: (p) => p.analytics },
  { to: "/app/users", label: "People", icon: Users, show: (p) => p.manage_users },
];

function initials(name: string) {
  return name
    .split(" ")
    .map((p) => p[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();
}

function Avatar({ name, size = "md" }: { name: string; size?: "sm" | "md" }) {
  return (
    <span
      aria-hidden
      className={clsx(
        "inline-flex shrink-0 items-center justify-center rounded-full bg-navy-600 font-semibold text-white",
        size === "sm" ? "size-7 text-[11px]" : "size-8 text-xs",
      )}
    >
      {initials(name)}
    </span>
  );
}

function NavLinks({ collapsed, onNavigate }: { collapsed?: boolean; onNavigate?: () => void }) {
  const me = useMe();
  return (
    <ul className="space-y-0.5">
      {NAV.filter((n) => n.show(me.permissions)).map((item) => (
        <li key={item.to}>
          <NavLink
            to={item.to}
            end={item.to === "/app"}
            onClick={onNavigate}
            title={collapsed ? item.label : undefined}
            className={({ isActive }) =>
              clsx(
                "relative flex h-9 items-center gap-3 rounded-md px-2.5 text-[13.5px] font-medium transition-colors",
                isActive ? "bg-navy-800 text-white" : "text-navy-200 hover:bg-navy-800/60 hover:text-white",
                collapsed && "justify-center px-0",
              )
            }
          >
            {({ isActive }) => (
              <>
                {isActive ? <span aria-hidden className="absolute top-1.5 bottom-1.5 left-0 w-[3px] rounded-r bg-signal" /> : null}
                <item.icon className="size-[18px] shrink-0" aria-hidden />
                <span className={clsx(collapsed && "sr-only")}>{item.label}</span>
              </>
            )}
          </NavLink>
        </li>
      ))}
    </ul>
  );
}

/** Profile + demo persona switcher. Lives at the bottom-left of the sidebar. */
function ProfileMenu({ collapsed }: { collapsed?: boolean }) {
  const me = useMe();
  const switcher = useSwitchPersona();
  const reset = useResetDemo();
  const toast = useToast();
  const navigate = useNavigate();
  const [confirmReset, setConfirmReset] = useState(false);

  async function switchTo(id: string, name: string) {
    try {
      await switcher.mutateAsync(id);
      toast.success(`Now viewing as ${name}`);
      navigate("/app");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Couldn't switch persona");
    }
  }

  return (
    <>
      <Dropdown.Root>
        <Dropdown.Trigger asChild>
          <button
            type="button"
            className={clsx(
              "flex w-full items-center gap-2.5 rounded-md p-2 text-left text-white hover:bg-navy-800",
              collapsed && "justify-center",
            )}
            data-testid="persona-switcher"
          >
            <Avatar name={me.user.display_name} />
            {collapsed ? <span className="sr-only">{me.user.display_name}, {me.user.role_label}</span> : null}
            {!collapsed ? (
              <>
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-[13px] font-semibold">{me.user.display_name}</span>
                  <span className="block truncate text-xs text-navy-300">{me.user.role_label}</span>
                </span>
                <ChevronsUpDown className="size-4 text-navy-300" aria-hidden />
              </>
            ) : null}
            <span className="sr-only">. Switch demo persona</span>
          </button>
        </Dropdown.Trigger>
        <Dropdown.Portal>
          <Dropdown.Content side="top" align="start" sideOffset={6} className="z-50 w-72 rounded-lg border border-line bg-surface p-1.5 shadow-pop">
            <Dropdown.Label className="px-2 pt-1 pb-1.5 text-[11px] font-semibold tracking-wide text-muted uppercase">Demo persona</Dropdown.Label>
            {me.personas.map((p) => (
              <Dropdown.Item
                key={p.id}
                onSelect={() => p.id !== me.user.id && void switchTo(p.id, p.display_name)}
                className={clsx(
                  "flex cursor-pointer items-center gap-2.5 rounded-md px-2 py-1.5 outline-none data-[highlighted]:bg-hover",
                  p.id === me.user.id && "bg-signal-soft",
                )}
              >
                <Avatar name={p.display_name} size="sm" />
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-[13px] font-medium text-ink">{p.display_name}</span>
                  <span className="block truncate text-xs text-muted">
                    {p.role_label} · {p.job_title}
                  </span>
                </span>
                {p.id === me.user.id ? <span className="text-xs font-medium text-muted">Current</span> : null}
              </Dropdown.Item>
            ))}
            <Dropdown.Separator className="my-1.5 h-px bg-line" />
            <Dropdown.Item
              onSelect={() => setConfirmReset(true)}
              className="flex cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 text-[13px] text-ink outline-none data-[highlighted]:bg-hover"
            >
              <RotateCcw className="size-4 text-muted" aria-hidden /> Reset demo data
            </Dropdown.Item>
            <Dropdown.Item
              onSelect={async () => {
                await api("/logout", { method: "POST" }).catch(() => undefined);
                window.location.assign("/");
              }}
              className="flex cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 text-[13px] text-ink outline-none data-[highlighted]:bg-hover"
            >
              <LogOut className="size-4 text-muted" aria-hidden /> Leave demo
            </Dropdown.Item>
          </Dropdown.Content>
        </Dropdown.Portal>
      </Dropdown.Root>
      <ConfirmDialog
        open={confirmReset}
        onOpenChange={setConfirmReset}
        title="Reset demo data?"
        description="Your workspace is replaced with a fresh copy of the sample data. Changes you made are discarded. Other visitors are not affected."
        confirmLabel="Reset workspace"
        tone="dark"
        onConfirm={async () => {
          await reset.mutateAsync();
          toast.success("Demo workspace reset");
          navigate("/app");
        }}
      />
    </>
  );
}

function SidebarFooter({ collapsed }: { collapsed?: boolean }) {
  const guide = useGuide();
  return (
    <div className="space-y-1 border-t border-navy-800 p-2">
      <button
        type="button"
        onClick={() => guide.setOpen(!guide.open)}
        aria-expanded={guide.open}
        className={clsx(
          "flex h-9 w-full items-center gap-3 rounded-md px-2.5 text-[13.5px] font-medium text-navy-200 hover:bg-navy-800/60 hover:text-white",
          collapsed && "justify-center px-0",
        )}
        title={collapsed ? TOURS[guide.tour].title : undefined}
      >
        <BookOpen className="size-[18px] shrink-0" aria-hidden />
        <span className={clsx(collapsed && "sr-only")}>{TOURS[guide.tour].title}</span>
        {!collapsed && guide.step > 0 ? <span className="ml-auto font-mono text-xs text-navy-300">{guide.step}/{guide.total}</span> : null}
      </button>
      <ProfileMenu collapsed={collapsed} />
    </div>
  );
}

function SiteSelect({ className }: { className?: string }) {
  const me = useMe();
  const { siteId, setSiteId } = useSiteFilter();
  const id = useId();
  useEffect(() => {
    if (siteId && !me.sites.some((s) => s.id === siteId)) setSiteId("");
  }, [me.sites, siteId, setSiteId]);
  return (
    <div className={clsx("flex items-center gap-2", className)}>
      <label htmlFor={id} className="sr-only">
        Site
      </label>
      <Select id={id} value={siteId} onChange={(e) => setSiteId(e.target.value)} className="h-9 w-full min-w-0 md:w-56">
        <option value="">All my sites ({me.sites.length})</option>
        {me.sites.map((s) => (
          <option key={s.id} value={s.id}>
            {s.code} · {s.name}
            {s.status === "archived" ? " (archived)" : ""}
          </option>
        ))}
      </Select>
    </div>
  );
}

const HIT_PATHS: Record<SearchHit["type"], string> = {
  hazard: "/app/hazards/",
  incident: "/app/incidents/",
  action: "/app/actions/",
  inspection: "/app/inspections/",
};

function GlobalSearch({ autoFocus, onDone }: { autoFocus?: boolean; onDone?: () => void }) {
  const [q, setQ] = useState("");
  const [debounced, setDebounced] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const navigate = useNavigate();
  const listId = useId();
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const t = window.setTimeout(() => setDebounced(q.trim()), 200);
    return () => window.clearTimeout(t);
  }, [q]);

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.key === "/" && !(e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement || e.target instanceof HTMLSelectElement)) {
        e.preventDefault();
        inputRef.current?.focus();
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const results = useQuery({
    queryKey: ["search", debounced],
    queryFn: () => api<SearchHit[]>("/search", { query: { q: debounced } }),
    enabled: debounced.length >= 2,
  });
  const hits = debounced.length >= 2 ? (results.data ?? []) : [];

  function go(hit: SearchHit) {
    navigate(HIT_PATHS[hit.type] + hit.id);
    setQ("");
    setOpen(false);
    onDone?.();
  }

  return (
    <div className="relative w-full md:max-w-sm">
      <Search className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-subtle" aria-hidden />
      <input
        ref={inputRef}
        type="search"
        role="combobox"
        aria-expanded={open && hits.length > 0}
        aria-controls={listId}
        aria-autocomplete="list"
        aria-activedescendant={active >= 0 ? `${listId}-${active}` : undefined}
        aria-label="Search records by reference or title"
        placeholder="Search HAZ-0001, titles…"
        autoFocus={autoFocus}
        value={q}
        onChange={(e) => {
          setQ(e.target.value);
          setOpen(true);
          setActive(-1);
        }}
        onFocus={() => setOpen(true)}
        onBlur={() => window.setTimeout(() => setOpen(false), 150)}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown") {
            e.preventDefault();
            setActive((a) => Math.min(hits.length - 1, a + 1));
          } else if (e.key === "ArrowUp") {
            e.preventDefault();
            setActive((a) => Math.max(-1, a - 1));
          } else if (e.key === "Enter" && active >= 0 && hits[active]) {
            e.preventDefault();
            go(hits[active]);
          } else if (e.key === "Escape") {
            setOpen(false);
          }
        }}
        className="h-9 w-full rounded-md border border-line-strong bg-surface pr-3 pl-8 text-[14px] placeholder:text-subtle"
      />
      {open && debounced.length >= 2 ? (
        <ul id={listId} role="listbox" aria-label="Search results" className="absolute top-full right-0 left-0 z-40 mt-1 max-h-80 overflow-auto rounded-lg border border-line bg-surface p-1 shadow-pop">
          {results.isLoading ? <li className="px-3 py-2 text-[13px] text-muted">Searching…</li> : null}
          {!results.isLoading && hits.length === 0 ? <li className="px-3 py-2 text-[13px] text-muted">No matching records you can see.</li> : null}
          {hits.map((hit, i) => (
            <li
              key={hit.id}
              id={`${listId}-${i}`}
              role="option"
              aria-selected={i === active}
              onMouseDown={(e) => {
                e.preventDefault();
                go(hit);
              }}
              className={clsx("flex cursor-pointer items-center gap-2.5 rounded-md px-2.5 py-2", i === active ? "bg-hover" : "hover:bg-hover")}
            >
              <span className="ref-id w-[84px] shrink-0 text-muted">{hit.reference}</span>
              <span className="min-w-0 flex-1 truncate text-[13px] text-ink">{hit.title}</span>
              <span className="shrink-0 text-xs text-muted">{label(STATUS_LABELS, hit.status)}</span>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}

function Bell_({ compact }: { compact?: boolean }) {
  const me = useMe();
  const n = me.unread_notifications;
  return (
    <Link
      to="/app/notifications"
      className={clsx("relative inline-flex size-9 items-center justify-center rounded-md text-ink hover:bg-hover", compact && "size-10")}
      aria-label={n > 0 ? `Notifications, ${n} unread` : "Notifications"}
    >
      <Bell className="size-[18px]" aria-hidden />
      {n > 0 ? (
        <span aria-hidden className="absolute top-1 right-1 min-w-[17px] rounded-full bg-danger px-1 text-center font-mono text-[10px] leading-[17px] font-semibold text-white">
          {n > 99 ? "99+" : n}
        </span>
      ) : null}
    </Link>
  );
}

function MobileDrawer({ open, onClose }: { open: boolean; onClose: () => void }) {
  const location = useLocation();
  // Close on any navigation, including re-navigating to the same path (e.g. after a persona switch).
  useEffect(() => onClose(), [location.key]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-40 md:hidden" role="dialog" aria-modal="true" aria-label="Menu">
      <button type="button" aria-label="Close menu" className="absolute inset-0 bg-navy-950/50" onClick={onClose} />
      <div className="on-dark absolute inset-y-0 left-0 flex w-[84%] max-w-xs flex-col bg-navy-900">
        <div className="flex h-14 items-center justify-between px-4">
          <Logo dark />
          <button type="button" onClick={onClose} className="rounded p-1.5 text-navy-200 hover:text-white" aria-label="Close menu">
            <X className="size-5" aria-hidden />
          </button>
        </div>
        <div className="px-3 pb-3">
          <SiteSelect />
        </div>
        <nav aria-label="Main" className="flex-1 overflow-y-auto px-2">
          <NavLinks onNavigate={onClose} />
        </nav>
        <SidebarFooter />
      </div>
    </div>
  );
}

function BottomBar({ onMenu }: { onMenu: () => void }) {
  const me = useMe();
  const tab = (to: string, text: string, Icon: typeof LayoutDashboard, end?: boolean) => (
    <NavLink to={to} end={end} className={({ isActive }) => clsx("flex flex-1 flex-col items-center justify-center gap-0.5 text-[11px] font-medium", isActive ? "text-navy-900" : "text-muted")}>
      {({ isActive }) => (
        <>
          <Icon className={clsx("size-5", isActive && "stroke-[2.4]")} aria-hidden />
          {text}
        </>
      )}
    </NavLink>
  );
  return (
    <nav aria-label="Quick" className="no-print fixed inset-x-0 bottom-0 z-30 flex h-16 border-t border-line bg-surface pb-[env(safe-area-inset-bottom)] md:hidden">
      {tab("/app", "Overview", LayoutDashboard, true)}
      {tab("/app/hazards", "Hazards", AlertTriangle)}
      {me.permissions.report ? (
        <div className="flex flex-1 items-center justify-center">
          <Link to="/app/hazards/new" className="flex size-12 items-center justify-center rounded-full bg-signal text-navy-900 shadow-pop" aria-label="Report a hazard">
            <Plus className="size-6 stroke-[2.5]" aria-hidden />
          </Link>
        </div>
      ) : null}
      {tab("/app/actions", "Actions", SquareCheckBig)}
      <button type="button" onClick={onMenu} className="flex flex-1 flex-col items-center justify-center gap-0.5 text-[11px] font-medium text-muted">
        <Menu className="size-5" aria-hidden />
        More
      </button>
    </nav>
  );
}

export function AppShell({ children }: { children?: ReactNode }) {
  const me = useMe();
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem("safesite.sidebar") === "collapsed");
  const [drawer, setDrawer] = useState(false);
  const [mobileSearch, setMobileSearch] = useState(false);
  const location = useLocation();
  const mainRef = useRef<HTMLElement>(null);

  useEffect(() => {
    localStorage.setItem("safesite.sidebar", collapsed ? "collapsed" : "expanded");
  }, [collapsed]);
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [location.pathname]);

  return (
    <div className="min-h-dvh bg-canvas">
      <a href="#main" className="sr-only z-50 rounded bg-signal px-3 py-2 font-semibold text-navy-900 focus:not-sr-only focus:fixed focus:top-2 focus:left-2">
        Skip to content
      </a>

      {/* Sidebar (tablet and desktop) */}
      <aside
        className={clsx(
          "on-dark no-print fixed inset-y-0 left-0 z-30 hidden flex-col bg-navy-900 transition-[width] md:flex",
          collapsed ? "w-16" : "w-60",
        )}
      >
        <div className={clsx("flex h-14 items-center", collapsed ? "justify-center" : "justify-between px-4")}>
          <Link to="/app" aria-label="SafeSite overview" className="rounded">
            {collapsed ? <LogoMark /> : <Logo dark />}
          </Link>
          {!collapsed ? (
            <button type="button" onClick={() => setCollapsed(true)} className="rounded p-1 text-navy-300 hover:text-white" aria-label="Collapse sidebar">
              <ChevronsLeft className="size-4" aria-hidden />
            </button>
          ) : null}
        </div>
        {collapsed ? (
          <button type="button" onClick={() => setCollapsed(false)} className="mx-auto mb-2 rounded p-1 text-navy-300 hover:text-white" aria-label="Expand sidebar">
            <ChevronsRight className="size-4" aria-hidden />
          </button>
        ) : null}
        <nav aria-label="Main" className="flex-1 overflow-y-auto px-2 pt-1">
          <NavLinks collapsed={collapsed} />
        </nav>
        <SidebarFooter collapsed={collapsed} />
      </aside>

      <div className={clsx("flex min-h-dvh flex-col transition-[padding]", collapsed ? "md:pl-16" : "md:pl-60")}>
        {/* Top bar */}
        <header className="no-print sticky top-0 z-20 border-b border-line bg-surface/95 backdrop-blur-sm">
          <div className="flex h-14 items-center gap-3 px-4 lg:px-6">
            <Link to="/app" className="md:hidden" aria-label="SafeSite overview">
              <Logo />
            </Link>
            <div className="hidden items-center gap-3 md:flex md:flex-1">
              <SiteSelect />
              <GlobalSearch />
            </div>
            <div className="ml-auto flex items-center gap-1.5">
              <button type="button" className="inline-flex size-10 items-center justify-center rounded-md hover:bg-hover md:hidden" aria-label="Search" onClick={() => setMobileSearch((v) => !v)}>
                <Search className="size-[18px]" aria-hidden />
              </button>
              <Bell_ />
              {me.permissions.report ? (
                <Link to="/app/hazards/new" className={buttonClass("primary", "md", "ml-1 max-md:hidden")}>
                  <Plus className="size-4" aria-hidden /> Report hazard
                </Link>
              ) : null}
            </div>
          </div>
          {mobileSearch ? (
            <div className="space-y-2 border-t border-line px-4 py-2.5 md:hidden">
              <GlobalSearch autoFocus onDone={() => setMobileSearch(false)} />
            </div>
          ) : null}
        </header>

        <main id="main" ref={mainRef} tabIndex={-1} className="flex-1 px-4 pt-5 pb-24 focus:outline-none md:pb-10 lg:px-6">
          <div className="mx-auto w-full max-w-[1320px]">{children ?? <Outlet />}</div>
        </main>
      </div>

      <GuidedDemo />
      <MobileDrawer open={drawer} onClose={() => setDrawer(false)} />
      <BottomBar onMenu={() => setDrawer(true)} />
    </div>
  );
}
