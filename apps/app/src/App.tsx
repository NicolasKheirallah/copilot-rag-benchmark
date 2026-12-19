import {
  FluentProvider,
  teamsHighContrastTheme,
  webDarkTheme,
  webLightTheme,
} from "@fluentui/react-components";
import { lazy, useEffect, useState } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { initSessionToken, setAuthFailureHandler, setSessionToken } from "./api/client";
import { AppShell } from "./components/AppShell";
import { SessionGate } from "./components/SessionGate";
import { WorkspaceGate } from "./components/WorkspaceGate";
import { useUiStore } from "./stores/ui";

// Route-level loading keeps page-only dependencies out of the entry chunk.
// Named page exports are adapted to React.lazy's default-export expectation.
const OverviewPage = lazy(() => import("./pages/Overview").then((module) => ({ default: module.OverviewPage })));
const DatasetsPage = lazy(() => import("./pages/Datasets").then((module) => ({ default: module.DatasetsPage })));
const DatasetDetailPage = lazy(() =>
  import("./pages/Datasets").then((module) => ({ default: module.DatasetDetailPage })),
);
const ProvidersPage = lazy(() => import("./pages/Providers").then((module) => ({ default: module.ProvidersPage })));
const BenchmarkBuilderPage = lazy(() =>
  import("./pages/BenchmarkBuilder").then((module) => ({ default: module.BenchmarkBuilderPage })),
);
const RunsPage = lazy(() => import("./pages/Runs").then((module) => ({ default: module.RunsPage })));
const RunDashboardPage = lazy(() =>
  import("./pages/RunDashboard").then((module) => ({ default: module.RunDashboardPage })),
);
const ResultsRedirect = lazy(() =>
  import("./pages/ResultsRedirect").then((module) => ({ default: module.ResultsRedirect })),
);
const ComparePage = lazy(() => import("./pages/Compare").then((module) => ({ default: module.ComparePage })));
const EvaluationLabPage = lazy(() =>
  import("./pages/EvaluationLab").then((module) => ({ default: module.EvaluationLabPage })),
);
const ReportsPage = lazy(() => import("./pages/Reports").then((module) => ({ default: module.ReportsPage })));
const SettingsPage = lazy(() => import("./pages/Settings").then((module) => ({ default: module.SettingsPage })));

function AppRoutes() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route index element={<OverviewPage />} />
        <Route path="datasets" element={<DatasetsPage />} />
        <Route path="datasets/:datasetId" element={<DatasetDetailPage />} />
        <Route path="providers" element={<ProvidersPage />} />
        <Route path="benchmarks" element={<BenchmarkBuilderPage />} />
        <Route path="runs" element={<RunsPage />} />
        <Route path="runs/:runId" element={<RunDashboardPage />} />
        <Route path="results" element={<ResultsRedirect />} />
        <Route path="compare" element={<ComparePage />} />
        <Route path="lab" element={<EvaluationLabPage />} />
        <Route path="reports" element={<ReportsPage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}

function useSystemDark(): boolean {
  const [dark, setDark] = useState(() =>
    typeof window !== "undefined" && window.matchMedia
      ? window.matchMedia("(prefers-color-scheme: dark)").matches
      : false,
  );
  useEffect(() => {
    if (!window.matchMedia) return;
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const handle = () => setDark(media.matches);
    media.addEventListener?.("change", handle);
    return () => media.removeEventListener?.("change", handle);
  }, []);
  return dark;
}

export function App() {
  const [hasSession, setHasSession] = useState<boolean>(() => initSessionToken());
  const [sessionNotice, setSessionNotice] = useState<string | null>(null);
  const themePreference = useUiStore((state) => state.theme);
  const density = useUiStore((state) => state.density);
  const reduceMotion = useUiStore((state) => state.reduceMotion);
  const systemDark = useSystemDark();
  const resolvedTheme =
    themePreference === "high-contrast"
      ? teamsHighContrastTheme
      : themePreference === "dark" || (themePreference === "system" && systemDark)
        ? webDarkTheme
        : webLightTheme;

  useEffect(() => {
    document.documentElement.dataset.theme = themePreference;
  }, [themePreference]);

  useEffect(() => {
    setAuthFailureHandler(() => {
      setHasSession(false);
      setSessionNotice(
        "The local engine rejected this tab's session token (HTTP 401). If you restarted the engine, its launch token has changed: open the new launch URL or paste the current token below to reconnect.",
      );
    });
    return () => setAuthFailureHandler(null);
  }, []);

  return (
    <FluentProvider theme={resolvedTheme} className="fluent-root">
      {hasSession ? (
        <div
          className="app-surface"
          data-density={density}
          data-reduce-motion={reduceMotion ? "true" : "false"}
        >
          <WorkspaceGate>
            <AppRoutes />
          </WorkspaceGate>
        </div>
      ) : (
        <SessionGate
          notice={sessionNotice}
          onAttach={(token) => {
            setSessionToken(token);
            setSessionNotice(null);
            setHasSession(true);
          }}
        />
      )}
    </FluentProvider>
  );
}
