import { Button, Tooltip } from "@fluentui/react-components";
import {
  ArrowSwapRegular,
  BeakerRegular,
  BoardRegular,
  ChevronLeftRegular,
  ChevronRightRegular,
  DataBarVerticalRegular,
  DatabaseRegular,
  DocumentRegular,
  HistoryRegular,
  PlayCircleRegular,
  PlugConnectedRegular,
  SearchRegular,
  SettingsRegular,
} from "@fluentui/react-icons";
import { useQuery } from "@tanstack/react-query";
import { Suspense, useEffect, useRef, useState, type ReactNode } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { api } from "../api/client";
import { isActiveStatus } from "../lib/format";
import { useUiStore } from "../stores/ui";
import { CommandPalette } from "./CommandPalette";
import { Kbd, LoadingBlock } from "./ui";

interface NavItem {
  to: string;
  label: string;
  icon: ReactNode;
  end?: boolean;
}

const primaryNav: NavItem[] = [
  { to: "/", label: "Overview", icon: <BoardRegular />, end: true },
  { to: "/datasets", label: "Datasets", icon: <DatabaseRegular /> },
  { to: "/providers", label: "Providers", icon: <PlugConnectedRegular /> },
  { to: "/benchmarks", label: "Benchmarks", icon: <PlayCircleRegular />, end: true },
  { to: "/runs", label: "Runs", icon: <HistoryRegular /> },
  { to: "/results", label: "Results", icon: <DataBarVerticalRegular /> },
  { to: "/compare", label: "Compare", icon: <ArrowSwapRegular />, end: true },
];

const secondaryNav: NavItem[] = [
  { to: "/lab", label: "Evaluation Lab", icon: <BeakerRegular /> },
  { to: "/reports", label: "Reports", icon: <DocumentRegular /> },
  { to: "/settings", label: "Settings", icon: <SettingsRegular /> },
];

function SidebarLink({ item, collapsed }: { item: NavItem; collapsed: boolean }) {
  const link = (
    <NavLink
      to={item.to}
      end={item.end}
      className="nav-link"
      aria-label={item.label}
    >
      <span className="nav-icon" aria-hidden>
        {item.icon}
      </span>
      <span className="nav-label">{item.label}</span>
    </NavLink>
  );
  return collapsed ? (
    <Tooltip content={item.label} relationship="label" positioning="after">
      {link}
    </Tooltip>
  ) : (
    link
  );
}

export function AppShell() {
  const collapsed = useUiStore((state) => state.sidebarCollapsed);
  const toggleSidebar = useUiStore((state) => state.toggleSidebar);
  const setPaletteOpen = useUiStore((state) => state.setPaletteOpen);
  const reduceMotion = useUiStore((state) => state.reduceMotion);
  const location = useLocation();
  const scrollRef = useRef<HTMLDivElement>(null);
  const previousPath = useRef(location.pathname);
  const [routeAnnouncement, setRouteAnnouncement] = useState("");
  const overview = useQuery({
    queryKey: ["overview"],
    queryFn: ({ signal }) => api.overview(signal),
    refetchInterval: (query) => (query.state.data?.runs.active ? 3000 : 15000),
  });

  useEffect(() => {
    const allNav = [...primaryNav, ...secondaryNav];
    const active =
      allNav.find((item) =>
        item.end ? location.pathname === item.to : location.pathname.startsWith(item.to),
      ) ?? allNav[0];
    document.title = `${active.label} · Copilot RAG Benchmark`;
    if (previousPath.current !== location.pathname) {
      previousPath.current = location.pathname;
      setRouteAnnouncement(`${active.label} page loaded`);
      scrollRef.current?.focus({ preventScroll: true });
    }
    scrollRef.current?.scrollTo({ top: 0, behavior: reduceMotion ? "auto" : "smooth" });
  }, [location.pathname, reduceMotion]);

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPaletteOpen(true);
      }
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "b") {
        const target = event.target as HTMLElement | null;
        const tag = target?.tagName?.toLowerCase();
        if (tag === "input" || tag === "textarea" || target?.isContentEditable) return;
        event.preventDefault();
        toggleSidebar();
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [setPaletteOpen, toggleSidebar]);

  const activeRun =
    overview.data?.active_runs?.[0] ??
    overview.data?.recent_runs.find((run) => isActiveStatus(run.status));
  const localProviders = overview.data?.providers.local_ready;
  const builtInProviders = overview.data?.providers.built_in;
  const isMac = typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform);

  return (
    <div className="app-frame" data-collapsed={collapsed ? "true" : "false"}>
      <a className="skip-link" href="#main-content">
        Skip to main content
      </a>
      <aside className="sidebar" aria-label="Application sidebar">
        <div className="brand">
          <div className="brand-mark" aria-hidden>
            CR
          </div>
          <div className="brand-copy">
            <span className="brand-name">Copilot RAG Benchmark</span>
            <span className="brand-caption">Local evaluation workbench</span>
          </div>
        </div>
        <button
          type="button"
          className="command-trigger"
          onClick={() => setPaletteOpen(true)}
          aria-label="Open command palette"
          title="Open command palette"
        >
          <span className="command-trigger-label">
            <SearchRegular aria-hidden />
            <span>Search or jump to…</span>
          </span>
          <Kbd>{isMac ? "⌘" : "Ctrl"} K</Kbd>
        </button>
        <nav className="nav" aria-label="Primary navigation">
          <div className="nav-section">Workbench</div>
          {primaryNav.map((item) => (
            <SidebarLink key={item.to} item={item} collapsed={collapsed} />
          ))}
          <div className="nav-section">Analysis</div>
          {secondaryNav.map((item) => (
            <SidebarLink key={item.to} item={item} collapsed={collapsed} />
          ))}
        </nav>
        <div className="sidebar-bottom">
          <Tooltip content={collapsed ? "Expand sidebar" : "Collapse sidebar"} relationship="description" positioning="after">
            <Button
              appearance="subtle"
              size="small"
              className="collapse-button"
              icon={collapsed ? <ChevronRightRegular /> : <ChevronLeftRegular />}
              onClick={toggleSidebar}
              aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              aria-pressed={collapsed}
            >
              <span className="nav-label">Collapse sidebar</span>
            </Button>
          </Tooltip>
          <div className="sidebar-footnote">v0.1 alpha · local-first · no cloud backend</div>
        </div>
      </aside>
      <div className="main-shell">
        <main className="page-scroll" ref={scrollRef} id="main-content" tabIndex={-1}>
          <div className="page-inner">
            <span className="sr-only" role="status" aria-live="polite">
              {routeAnnouncement}
            </span>
            <Suspense fallback={<LoadingBlock label="Loading this view…" />}>
              <Outlet />
            </Suspense>
          </div>
        </main>
        <footer className="statusbar" aria-label="Application status">
          <div className="statusbar-group">
            {activeRun ? (
              <span className="statusbar-item">
                <span className="status-dot is-active" aria-hidden />
                <span>
                  <a href={`/runs/${activeRun.id}`}>
                    {activeRun.status === "paused" ? "Paused" : "Active"}: {activeRun.name}
                  </a>{" "}
                  · {Math.round((activeRun.completed_items / Math.max(activeRun.total_items, 1)) * 100)}%
                </span>
              </span>
            ) : (
              <span className="statusbar-item">
                <span className="status-dot is-muted" aria-hidden />
                <span>No active benchmark</span>
              </span>
            )}
            <span className="statusbar-item is-optional">
              <span className={`status-dot ${overview.isError ? "" : "status-dot-ok"}`} aria-hidden />
              <span>{overview.isError ? "Local engine unavailable" : "Local engine connected"}</span>
            </span>
          </div>
          <div className="statusbar-group">
            <span className="statusbar-item is-optional">
              {localProviders ?? "—"} of {builtInProviders ?? "—"} built-in providers ready locally
            </span>
            <span className="statusbar-item">v{overview.data?.app.version ?? "0.1.0"} alpha</span>
          </div>
        </footer>
      </div>
      <CommandPalette />
    </div>
  );
}
