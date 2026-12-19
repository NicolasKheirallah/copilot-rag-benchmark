import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import type { Overview, PreflightResponse } from "../api/types";
import {
  makeCapabilities,
  makeComparabilityReport,
  makeDatasetSummary,
  makeProviderDefinition,
} from "../test/fixtures";
import { BenchmarkBuilderPage } from "./BenchmarkBuilder";

vi.mock("../api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api/client")>();
  return {
    ...actual,
    api: {
      ...actual.api,
      datasets: vi.fn(),
      providers: vi.fn(),
      overview: vi.fn(),
      preflight: vi.fn(),
      startBenchmark: vi.fn(),
    },
  };
});

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

function makeOverview(
  defaults = { k: 10, concurrency: 9, bootstrap_samples: 1000, max_retries: 2 },
  storeRaw = true,
): Overview {
  return {
    ok: true,
    generated_at: "2026-01-01T10:00:00Z",
    app: { name: "Copilot RAG Benchmark", version: "0.1.0", phase: "v0.1 foundation", workspace: "/tmp/workspace" },
    datasets: { count: 1, documents: 2, queries: 2, judgments: 2, query_languages: { en: 2 } },
    providers: { built_in: 7, local_ready: 4, live_verified: 0, credentials_detected: 0 },
    runs: { total: 0, completed: 0, active: 0, failed: 0 },
    recent_runs: [],
    latest_run: null,
    latest_providers: [],
    quality_trend: [],
    performance_trend: [],
    regression_alerts: [],
    defaults,
    privacy: { store_raw_responses: storeRaw, allow_external_content_upload: false, allow_network_in_doctor: false },
    workspace_config_name: "default",
    supported_report_formats: ["html", "md", "json", "csv"],
  };
}

function makePreflight(): PreflightResponse {
  return {
    ok: true,
    preflight: {
      comparability: makeComparabilityReport(),
      filter_errors: {},
      expected_calls: 2,
      query_count: 2,
      provider_count: 1,
      can_run: true,
      blocking_reasons: [],
      providers: [
        {
          id: "local-bm25",
          provider: "local-bm25",
          name: "BM25 baseline",
          execution_mode: "local",
          capabilities: makeCapabilities(),
        },
      ],
    },
    dataset: {
      id: "synthetic-enterprise",
      version: "1.0.0",
      name: "Synthetic Enterprise Retrieval Suite",
      synthetic: true,
      sha256: "abc123",
    },
    advisories: [],
  };
}

function renderBuilder() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return {
    queryClient,
    ...render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={["/benchmarks"]}>
          <Routes>
            <Route path="/benchmarks" element={<BenchmarkBuilderPage />} />
            <Route path="/runs/:runId" element={<div>Run page landed</div>} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    ),
  };
}

describe("BenchmarkBuilder workspace defaults", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(api.datasets).mockResolvedValue({
      ok: true,
      datasets: [makeDatasetSummary()],
    });
    vi.mocked(api.providers).mockResolvedValue({
      ok: true,
      providers: [makeProviderDefinition()],
    });
    vi.mocked(api.preflight).mockResolvedValue(makePreflight());
    vi.mocked(api.startBenchmark).mockResolvedValue({
      ok: true,
      run_id: "run_9",
      job_id: "job_9",
      status: "queued",
      run_status: "pending",
    });
  });

  it("applies late overview defaults only to fields the user has not edited", async () => {
    const user = userEvent.setup();
    const pendingOverview = deferred<Overview>();
    vi.mocked(api.overview).mockReturnValue(pendingOverview.promise);
    renderBuilder();
    await screen.findByRole("heading", { name: "1. Select a dataset" });

    await user.click(screen.getByRole("button", { name: /Retrieval/ }));
    await screen.findByRole("heading", { name: "3. Retrieval and result limit" });
    fireEvent.change(screen.getByLabelText("Top-K"), { target: { value: "7" } });
    expect(screen.getByLabelText("Top-K")).toHaveValue(7);

    await user.click(screen.getByRole("button", { name: /Execution/ }));
    await screen.findByRole("heading", { name: "5. Execution and evidence capture" });
    fireEvent.change(screen.getByLabelText("Concurrent provider calls"), { target: { value: "1" } });
    fireEvent.change(screen.getByLabelText("Bootstrap resamples"), { target: { value: "42" } });
    const rawSwitch = screen.getByRole("switch", { name: "Retain raw provider responses locally" });
    expect(rawSwitch).toBeDisabled();

    await act(async () => {
      pendingOverview.resolve(makeOverview(undefined, false));
    });
    await waitFor(() => expect(rawSwitch).toBeEnabled());
    expect(screen.getByLabelText("Concurrent provider calls")).toHaveValue(1);
    expect(screen.getByLabelText("Bootstrap resamples")).toHaveValue(42);
    // Untouched privacy default was applied from the workspace overview.
    expect(rawSwitch).not.toBeChecked();

    await user.click(screen.getByRole("button", { name: /Retrieval/ }));
    await screen.findByRole("heading", { name: "3. Retrieval and result limit" });
    expect(screen.getByLabelText("Top-K")).toHaveValue(7);
  });

  it("keeps an explicit raw-storage choice when a late overview arrives after an error", async () => {
    const user = userEvent.setup();
    vi.mocked(api.overview)
      .mockRejectedValueOnce(new Error("overview temporarily unavailable"))
      .mockResolvedValue(makeOverview(undefined, false));
    const { queryClient } = renderBuilder();
    await screen.findByRole("heading", { name: "1. Select a dataset" });
    await user.click(screen.getByRole("button", { name: /Execution/ }));
    await screen.findByRole("heading", { name: "5. Execution and evidence capture" });

    const rawSwitch = screen.getByRole("switch", { name: "Retain raw provider responses locally" });
    await waitFor(() => expect(screen.getByText(/Workspace default unavailable/)).toBeInTheDocument());
    expect(rawSwitch).toBeEnabled();
    await user.click(rawSwitch);
    expect(rawSwitch).toBeChecked();

    await act(async () => {
      await queryClient.invalidateQueries({ queryKey: ["overview"] });
    });
    await waitFor(() => expect(screen.getByLabelText("Concurrent provider calls")).toHaveValue(9));
    expect(rawSwitch).toBeChecked();
  });

  it("keeps the loaded builder step and warns when datasets metadata refresh fails", async () => {
    vi.mocked(api.overview).mockResolvedValue(makeOverview());
    vi.mocked(api.datasets)
      .mockResolvedValueOnce({ ok: true, datasets: [makeDatasetSummary()] })
      .mockRejectedValueOnce(new Error("builder datasets refresh failed"));
    const { queryClient } = renderBuilder();
    expect(await screen.findByRole("heading", { name: "1. Select a dataset" })).toBeInTheDocument();
    await act(async () => {
      await queryClient.invalidateQueries({ queryKey: ["datasets"] });
    });
    await waitFor(() => expect(api.datasets).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("Builder metadata refresh interrupted")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "1. Select a dataset" })).toBeInTheDocument();
  });

  it("omits store_raw_responses from preflight and start payloads while overview is unavailable", async () => {
    const user = userEvent.setup();
    vi.mocked(api.overview).mockReturnValue(new Promise<Overview>(() => undefined));
    renderBuilder();
    await screen.findByRole("heading", { name: "1. Select a dataset" });
    await user.click(screen.getByRole("button", { name: /Review & run/ }));
    await screen.findByRole("heading", { name: "6. Review comparability and run" });

    const start = screen.getByRole("button", { name: "Start benchmark" });
    await waitFor(() => expect(start).toBeEnabled());
    const preflightPayload = vi.mocked(api.preflight).mock.calls[0][0];
    expect(preflightPayload).not.toHaveProperty("store_raw_responses");

    await user.click(start);
    await waitFor(() => expect(api.startBenchmark).toHaveBeenCalledTimes(1));
    const startPayload = vi.mocked(api.startBenchmark).mock.calls[0][0];
    expect(startPayload).not.toHaveProperty("store_raw_responses");
    expect(startPayload.k).toBe(5);
    expect(startPayload.concurrency).toBe(2);
    expect(startPayload.bootstrap_samples).toBe(500);
    expect(await screen.findByText("Run page landed")).toBeInTheDocument();
  });
});
