import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useParams } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { makeCompareResponse, makeRunListItem } from "../test/fixtures";
import { ComparePage, pairableMetricEntries } from "./Compare";
import { ResultsRedirect } from "./ResultsRedirect";

vi.mock("../api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api/client")>();
  return {
    ...actual,
    api: {
      ...actual.api,
      runs: vi.fn(),
      compare: vi.fn(),
    },
  };
});

function RunProbe() {
  const { runId } = useParams();
  return <div>Latest run dashboard {runId}</div>;
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((res) => {
    resolve = res;
  });
  return { promise, resolve };
}

describe("Compare", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("keeps micro coverage out of the paired metric differences table", () => {
    const entries = pairableMetricEntries(makeCompareResponse());
    expect(entries.map(([key]) => key)).toEqual(["ndcg@5"]);
    const unpairable = makeCompareResponse();
    unpairable.metrics = { "coverage@5": unpairable.metrics["coverage@5"] };
    expect(pairableMetricEntries(unpairable)).toEqual([]);
  });

  it("drops the bogus coverage row and refreshes paired output when an active run progresses", async () => {
    let currentRun = makeRunListItem({ status: "running", completed_items: 10, failed_items: 0, finished_at: null });
    vi.mocked(api.runs).mockImplementation(async () => ({ ok: true, runs: [currentRun] }));
    const secondCompare = deferred<ReturnType<typeof makeCompareResponse>>();
    vi.mocked(api.compare)
      .mockResolvedValueOnce(makeCompareResponse({ leftMean: 0.9, rightMean: 0.88 }))
      .mockReturnValueOnce(secondCompare.promise);

    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter
          initialEntries={[
            "/compare?leftRun=run_1&leftProvider=local-bm25&rightRun=run_1&rightProvider=local-hybrid",
          ]}
        >
          <Routes>
            <Route path="/compare" element={<ComparePage />} />
            <Route path="/benchmarks" element={<div>Benchmarks page</div>} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );

    await screen.findByRole("heading", { name: "Metric differences" });
    expect(screen.getByText("0.900")).toBeInTheDocument();
    expect(screen.getByText("Power & MDE planning")).toBeInTheDocument();
    expect(screen.getByText(/MDE at n=27 is 0\.060/)).toBeInTheDocument();
    expect(screen.getByText("Reading effect sizes and uncertainty")).toBeInTheDocument();
    expect(screen.getByText(/no universal small\/medium\/large thresholds/)).toBeInTheDocument();
    expect(screen.getByText(/probability the null is true/)).toBeInTheDocument();
    expect(screen.getByText(/about 17 paired queries/)).toBeInTheDocument();
    expect(screen.getByText("0.880")).toBeInTheDocument();
    expect(screen.queryByText(/Coverage \(micro\)/)).not.toBeInTheDocument();
    expect(screen.queryByText("not estimated")).not.toBeInTheDocument();

    // The next runs poll sees more completed calls on the active run.
    currentRun = makeRunListItem({ status: "completed", completed_items: 54, failed_items: 0 });
    await act(async () => {
      await queryClient.invalidateQueries({ queryKey: ["runs"] });
    });
    await waitFor(() => expect(api.compare).toHaveBeenCalledTimes(2));
    expect(screen.queryByText("0.900")).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Metric differences" })).not.toBeInTheDocument();
    expect(screen.getByText("Computing paired differences and bootstrap intervals…")).toBeInTheDocument();

    await act(async () => {
      secondCompare.resolve(makeCompareResponse({ leftMean: 0.8, rightMean: 0.86, difference: 0.06 }));
    });
    await screen.findByRole("heading", { name: "Metric differences" });
    expect(screen.getByText("0.800")).toBeInTheDocument();
    expect(screen.getByText("0.860")).toBeInTheDocument();
    expect(screen.getAllByText("+0.060").length).toBeGreaterThan(0);
    expect(screen.queryByText(/Coverage \(micro\)/)).not.toBeInTheDocument();
  });

  it("keeps the last loaded eligible runs and warns when their background refresh fails", async () => {
    vi.mocked(api.runs)
      .mockResolvedValueOnce({ ok: true, runs: [makeRunListItem()] })
      .mockRejectedValueOnce(new Error("compare runs refresh failed"));
    vi.mocked(api.compare).mockResolvedValue(makeCompareResponse());
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter
          initialEntries={[
            "/compare?leftRun=run_1&leftProvider=local-bm25&rightRun=run_1&rightProvider=local-hybrid",
          ]}
        >
          <Routes>
            <Route path="/compare" element={<ComparePage />} />
            <Route path="/benchmarks" element={<div>Benchmarks page</div>} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    expect(await screen.findByRole("heading", { name: "Metric differences" })).toBeInTheDocument();
    await act(async () => {
      await queryClient.invalidateQueries({ queryKey: ["runs"] });
    });
    await waitFor(() => expect(api.runs).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("Live runs refresh interrupted")).toBeInTheDocument();
    expect(screen.getByLabelText("Run", { selector: "#compare-left-run" })).toBeInTheDocument();
    expect(screen.getAllByRole("option", { name: /UI benchmark/ }).length).toBeGreaterThan(0);
  });

  it("evaluates the gate through the API using a selected metric and validated tolerance", async () => {
    vi.mocked(api.runs).mockResolvedValue({
      ok: true,
      runs: [makeRunListItem({ status: "completed", completed_items: 54, failed_items: 0 })],
    });
    const initial = makeCompareResponse({ leftMean: 0.9, rightMean: 0.82, difference: -0.08 });
    const gated = makeCompareResponse({ leftMean: 0.9, rightMean: 0.82, difference: -0.08 });
    gated.regression_gate = {
      metric: "ndcg@5",
      max_drop: 0.02,
      decision: "regression_detected",
      regressed: true,
      comparison_status: "comparable",
      rankings_allowed: true,
      direction: "higher_is_better",
      difference: -0.08,
      ci_low: -0.12,
      ci_high: -0.03,
      n: 27,
      rule: "Regress only when the paired difference <= -max_drop AND the 95% CI upper bound < 0.",
      caveat: "Paired query-level CI only.",
    };
    vi.mocked(api.compare).mockImplementation(async (params) => (params.gateMetric ? gated : initial));

    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter
          initialEntries={[
            "/compare?leftRun=run_1&leftProvider=local-bm25&rightRun=run_1&rightProvider=local-hybrid",
          ]}
        >
          <Routes>
            <Route path="/compare" element={<ComparePage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );

    await screen.findByRole("heading", { name: "Metric differences" });
    expect(screen.getByText(/No gate has been evaluated/)).toBeInTheDocument();
    expect(screen.getByLabelText("Gate metric")).toHaveValue("ndcg@5");
    expect(screen.getByLabelText("Maximum allowed drop (0–1)")).toHaveValue(0.02);

    fireEvent.change(screen.getByLabelText("Maximum allowed drop (0–1)"), { target: { value: "1.5" } });
    fireEvent.click(screen.getByRole("button", { name: "Evaluate gate" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("from 0 to 1");
    expect(api.compare).toHaveBeenCalledTimes(1);

    fireEvent.change(screen.getByLabelText("Maximum allowed drop (0–1)"), { target: { value: "0.02" } });
    fireEvent.click(screen.getByRole("button", { name: "Evaluate gate" }));
    await waitFor(() => expect(api.compare).toHaveBeenCalledTimes(2));
    expect(vi.mocked(api.compare).mock.calls.at(-1)?.[0]).toMatchObject({
      gateMetric: "ndcg@5",
      maxDrop: 0.02,
    });
    expect(await screen.findByText("Regression detected")).toBeInTheDocument();
    expect(screen.getByText(/Paired difference \(right − left\):/)).toHaveTextContent("−0.080");
    expect(screen.getByText(/Regress only when/)).toBeInTheDocument();
  });
});


describe("ResultsRedirect retained runs", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("opens the latest completed run by completion time, skipping runs without completed items", async () => {
    vi.mocked(api.runs).mockResolvedValue({
      ok: true,
      runs: [
        makeRunListItem({
          id: "run_created_first_finished_last", status: "completed", completed_items: 54,
          created_at: "2026-12-19T10:00:00+00:00", finished_at: "2026-12-19T12:00:00+00:00",
        }),
        makeRunListItem({
          id: "run_created_later_finished_first", status: "completed_with_errors", completed_items: 54,
          created_at: "2026-12-19T11:00:00+00:00", finished_at: "2026-12-19T11:30:00+00:00",
        }),
        makeRunListItem({
          id: "run_newest_but_unfinished", status: "running", completed_items: 0,
          created_at: "2026-12-19T12:30:00+00:00", finished_at: null,
        }),
      ],
    });
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={["/"]}>
          <Routes>
            <Route path="/" element={<ResultsRedirect />} />
            <Route path="/runs/:runId" element={<RunProbe />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    expect(await screen.findByText("Latest run dashboard run_created_first_finished_last")).toBeInTheDocument();
  });

  it("keeps its loaded empty-results state and warns when the runs refresh fails", async () => {
    vi.mocked(api.runs)
      .mockResolvedValueOnce({ ok: true, runs: [] })
      .mockRejectedValueOnce(new Error("results redirect runs refresh failed"));
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={["/"]}>
          <Routes>
            <Route path="/" element={<ResultsRedirect />} />
            <Route path="/runs/:runId" element={<div>Latest run dashboard</div>} />
            <Route path="/benchmarks" element={<div>Benchmarks page</div>} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    expect(await screen.findByText("No completed benchmark results yet")).toBeInTheDocument();
    await act(async () => {
      await queryClient.invalidateQueries({ queryKey: ["runs"] });
    });
    await waitFor(() => expect(api.runs).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("Results runs refresh interrupted")).toBeInTheDocument();
    expect(screen.getByText("No completed benchmark results yet")).toBeInTheDocument();
  });
});


describe("Compare opt-in simulation", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("requests and renders simulation-based power only after the switch is enabled", async () => {
    vi.mocked(api.runs).mockResolvedValue({ ok: true, runs: [makeRunListItem()] });
    const baseline = makeCompareResponse();
    const simulated = makeCompareResponse();
    simulated.metrics["ndcg@5"].power_simulation = {
      available: true,
      simulations: 1000,
      seed: 7,
      alpha: 0.05,
      tolerance: 0.05,
      observed_n: 27,
      n_pairs: 27,
      observed_mean_difference: 0.04,
      observed_sd_difference: 0.1,
      assumptions: "Normal sample-mean model; planning aid only.",
      effect_rows: [
        {
          effect: 0.04,
          power_estimate: 0.62,
          monte_carlo_standard_error: 0.015,
          power_ci_low: 0.59,
          power_ci_high: 0.65,
          analytic_power: 0.615,
          within_tolerance: true,
        },
      ],
    };
    vi.mocked(api.compare).mockImplementation(async (params) =>
      params.powerSimulation ? simulated : baseline,
    );
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter
          initialEntries={[
            "/compare?leftRun=run_1&leftProvider=local-bm25&rightRun=run_1&rightProvider=local-hybrid",
          ]}
        >
          <Routes>
            <Route path="/compare" element={<ComparePage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    await screen.findByRole("heading", { name: "Metric differences" });
    const toggle = screen.getByRole("switch", { name: "Include simulation-based power check" });
    expect(toggle).not.toBeChecked();
    expect(screen.queryByText(/Simulation-based power check/)).not.toBeInTheDocument();
    fireEvent.click(toggle);
    await waitFor(() => expect(api.compare).toHaveBeenCalledTimes(2));
    expect(vi.mocked(api.compare).mock.calls.at(-1)?.[0]).toMatchObject({ powerSimulation: true });
    expect(await screen.findByText(/Simulation-based power check/)).toBeInTheDocument();
    expect(screen.getByText(/effect 0\.040 → power 62%/)).toBeInTheDocument();
    expect(screen.getByText(/analytic 62%/)).toBeInTheDocument();
  });
});


describe("Compare equivalence margin", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("applies a positive margin, requests TOST results and rejects invalid input", async () => {
    vi.mocked(api.runs).mockResolvedValue({ ok: true, runs: [makeRunListItem()] });
    const baseline = makeCompareResponse();
    const tested = makeCompareResponse();
    tested.metrics["ndcg@5"].equivalence = {
      available: true,
      margin: 0.05,
      alpha: 0.05,
      n: 27,
      mean_difference: 0.04,
      sd_difference: 0.08,
      ci_low: 0.01,
      ci_high: 0.07,
      ci_level: 0.9,
      p_value_lower: 0.001,
      p_value_upper: 0.001,
      p_value: 0.001,
      equivalent: true,
    };
    vi.mocked(api.compare).mockImplementation(async (params) =>
      params.equivalenceMargin !== undefined ? tested : baseline,
    );
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter
          initialEntries={[
            "/compare?leftRun=run_1&leftProvider=local-bm25&rightRun=run_1&rightProvider=local-hybrid",
          ]}
        >
          <Routes>
            <Route path="/compare" element={<ComparePage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    await screen.findByRole("heading", { name: "Metric differences" });
    expect(screen.getByText("Equivalence testing (TOST)")).toBeInTheDocument();
    const margin = screen.getByLabelText(/Equivalence margin/);
    fireEvent.change(margin, { target: { value: "0" } });
    fireEvent.click(screen.getByRole("button", { name: "Apply equivalence margin" }));
    expect(screen.getByRole("alert").textContent).toContain("positive finite margin");
    expect(api.compare).toHaveBeenCalledTimes(1);
    fireEvent.change(margin, { target: { value: "0.05" } });
    fireEvent.click(screen.getByRole("button", { name: "Apply equivalence margin" }));
    await waitFor(() => expect(api.compare).toHaveBeenCalledTimes(2));
    expect(vi.mocked(api.compare).mock.calls.at(-1)?.[0]).toMatchObject({ equivalenceMargin: 0.05 });
    expect(await screen.findByText(/Paired TOST at pre-registered margin/)).toBeInTheDocument();
    expect(screen.getByText("equivalent")).toBeInTheDocument();
    expect(screen.getByText(/TOST p= 0.001/)).toBeInTheDocument();
  });
});


describe("Compare category-clustered bootstrap", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("requests category clusters only when opted in and shows cluster CI diagnostics", async () => {
    vi.mocked(api.runs).mockResolvedValue({ ok: true, runs: [makeRunListItem()] });
    const baseline = makeCompareResponse();
    const clustered = makeCompareResponse();
    clustered.cluster_by = "category";
    clustered.metrics["ndcg@5"].cluster_bootstrap = {
      available: true,
      n: 27,
      clusters: 9,
      ci_low: -0.01,
      ci_high: 0.08,
      max_cluster_size: 5,
      singleton_clusters: 2,
      small_sample_warning: null,
    };
    vi.mocked(api.compare).mockImplementation(async (params) => (params.clusterBy ? clustered : baseline));
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter
          initialEntries={[
            "/compare?leftRun=run_1&leftProvider=local-bm25&rightRun=run_1&rightProvider=local-hybrid",
          ]}
        >
          <Routes>
            <Route path="/compare" element={<ComparePage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    await screen.findByRole("heading", { name: "Metric differences" });
    expect(screen.queryByText(/clusters; cluster CI/)).not.toBeInTheDocument();
    expect(api.compare).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("switch", { name: "Cluster bootstrap by query category" }));
    await waitFor(() => expect(api.compare).toHaveBeenCalledTimes(2));
    expect(vi.mocked(api.compare).mock.calls.at(-1)?.[0]).toMatchObject({ clusterBy: "category" });
    expect(await screen.findByText(/9 clusters; cluster CI/)).toBeInTheDocument();
    expect(screen.getByText(/max cluster n=5/)).toBeInTheDocument();
  });
});
