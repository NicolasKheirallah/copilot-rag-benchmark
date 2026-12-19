import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import type { Overview, RunListItem } from "../api/types";
import { makeRunListItem } from "../test/fixtures";
import { OverviewPage } from "./Overview";
import { SettingsPage } from "./Settings";
import { RunsPage } from "./Runs";

vi.mock("../api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api/client")>();
  return { ...actual, api: { ...actual.api, overview: vi.fn(), runs: vi.fn() } };
});

function makeOverview(latestRun: RunListItem | null): Overview {
  return {
    ok: true,
    generated_at: "2026-01-01T10:00:00Z",
    app: { name: "Copilot RAG Benchmark", version: "0.1.0", phase: "v0.1 foundation", workspace: "/tmp/workspace" },
    datasets: { count: 1, documents: 2, queries: 27, judgments: 2, query_languages: { en: 2 } },
    providers: { built_in: 7, local_ready: 4, live_verified: 0, credentials_detected: 0 },
    runs: { total: 1, completed: 1, active: 0, failed: 0 },
    recent_runs: latestRun ? [latestRun] : [],
    latest_run: latestRun,
    latest_providers: [],
    quality_trend: [],
    performance_trend: [],
    regression_alerts: [],
    defaults: { k: 5, concurrency: 2, bootstrap_samples: 100, max_retries: 1 },
    privacy: { store_raw_responses: true, allow_external_content_upload: false, allow_network_in_doctor: false },
    workspace_config_name: "default",
    supported_report_formats: ["html", "md", "json", "csv"],
  };
}

function renderWithClient(element: React.ReactElement) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return {
    ...render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter>{element}</MemoryRouter>
      </QueryClientProvider>,
    ),
    queryClient,
  };
}

describe("query-subset visibility outside the run dashboard", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("warns on Overview when the latest benchmark is a query-subset run", async () => {
    const subset = makeRunListItem({
      id: "run_subset",
      name: "Retry failed · source",
      selected_query_count: 1,
      dataset_query_count: 27,
    });
    vi.mocked(api.overview).mockResolvedValue(makeOverview(subset));
    renderWithClient(<OverviewPage />);
    expect(await screen.findByText("Latest benchmark is a query-subset run")).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1, name: "Overview" })).toBeInTheDocument();
    expect(screen.getByText(/covers 1 selected query ID, not the full dataset/)).toBeInTheDocument();
    expect(screen.getByText(/Query selection · 1 query/)).toBeInTheDocument();
    expect(screen.getByText(/Configuration reproducibility only: external Microsoft 365 index state/)).toBeInTheDocument();
  });

  it("keeps the last loaded overview and warns when a background refresh fails", async () => {
    const subset = makeRunListItem({
      id: "run_subset",
      name: "Retry failed · source",
      selected_query_count: 1,
      dataset_query_count: 27,
    });
    vi.mocked(api.overview)
      .mockResolvedValueOnce(makeOverview(subset))
      .mockRejectedValueOnce(new Error("overview refresh temporarily unavailable"));
    const { queryClient } = renderWithClient(<OverviewPage />);
    expect(await screen.findByText("Latest benchmark is a query-subset run")).toBeInTheDocument();

    await act(async () => {
      await queryClient.invalidateQueries({ queryKey: ["overview"] });
    });
    await waitFor(() => expect(api.overview).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("Live overview refresh interrupted")).toBeInTheDocument();
    expect(screen.getByText("Latest benchmark is a query-subset run")).toBeInTheDocument();
    expect(screen.queryByText("overview refresh temporarily unavailable")).not.toBeInTheDocument();
  });

  it("keeps the loaded runs list and warns when a background refresh fails", async () => {
    const subset = makeRunListItem({ id: "run_subset", name: "Retry failed · CLI", selected_query_count: 2 });
    vi.mocked(api.runs)
      .mockResolvedValueOnce({ ok: true, runs: [subset] })
      .mockRejectedValueOnce(new Error("runs refresh temporarily unavailable"));
    const { queryClient } = renderWithClient(<RunsPage />);
    expect(await screen.findByRole("link", { name: "Retry failed · CLI" })).toBeInTheDocument();

    await act(async () => {
      await queryClient.invalidateQueries({ queryKey: ["runs"] });
    });
    await waitFor(() => expect(api.runs).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("Live runs refresh interrupted")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Retry failed · CLI" })).toBeInTheDocument();
    expect(screen.queryByText("runs refresh temporarily unavailable")).not.toBeInTheDocument();
  });

  it("labels a subset run in the Runs list", async () => {
    const subset = makeRunListItem({ id: "run_subset", name: "Retry failed · CLI", selected_query_count: 2 });
    vi.mocked(api.runs).mockResolvedValue({ ok: true, runs: [subset] });
    renderWithClient(<RunsPage />);
    expect(await screen.findByRole("link", { name: "Retry failed · CLI" })).toBeInTheDocument();
    expect(screen.getByText("Query selection · 2 queries")).toBeInTheDocument();
  });
});


describe("Settings workspace configuration retained data", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("keeps the loaded workspace configuration and warns when its background refresh fails", async () => {
    vi.mocked(api.overview)
      .mockResolvedValueOnce(makeOverview(null))
      .mockRejectedValueOnce(new Error("settings overview refresh failed"));
    const { queryClient } = renderWithClient(<SettingsPage />);
    expect(await screen.findByText("/tmp/workspace")).toBeInTheDocument();
    await act(async () => {
      await queryClient.invalidateQueries({ queryKey: ["overview"] });
    });
    await waitFor(() => expect(api.overview).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("Workspace configuration refresh interrupted")).toBeInTheDocument();
    expect(screen.getByText("/tmp/workspace")).toBeInTheDocument();
  });
});
