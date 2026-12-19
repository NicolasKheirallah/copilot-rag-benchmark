import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { makeMetric, makeQueryDetail, makeQueryRow, makeRunDetail } from "../test/fixtures";
import { RunDashboardPage } from "./RunDashboard";

vi.mock("../api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api/client")>();
  return {
    ...actual,
    api: {
      ...actual.api,
      run: vi.fn(),
      runThresholdSensitivity: vi.fn().mockResolvedValue({
        ok: true,
        run_id: "run_1",
        primary_relevance_threshold: 1,
        k: 5,
        method: "completed-responses-only auxiliary recomputation",
        caveat: "Completed responses only.",
        thresholds: [],
      }),
      queryDetail: vi.fn(),
      controlRun: vi.fn(),
      retryFailed: vi.fn(),
    },
  };
});

function LocationProbe() {
  const location = useLocation();
  return <output data-testid="location">{`${location.pathname}${location.search}`}</output>;
}

function renderDashboard(entry: string) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return {
    queryClient,
    ...render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={[entry]}>
          <Routes>
            <Route
              path="/runs/:runId"
              element={
                <>
                  <RunDashboardPage />
                  <LocationProbe />
                </>
              }
            />
            <Route path="/runs" element={<div>Runs list</div>} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    ),
  };
}

function failedDetail() {
  return makeRunDetail({
    status: "failed",
    providers: [{ provider_id: "local-bm25", name: "BM25 baseline" }],
    counts: { pending: 0, running: 0, completed: 0, failed: 2, cancelled: 0 },
    queryResults: [
      makeQueryRow({ queryId: "q1", status: "failed" }),
      makeQueryRow({ queryId: "q2", status: "failed" }),
    ],
  });
}

function failedQueryDetail() {
  return makeQueryDetail({
    providerStatus: "failed",
    providerError: {
      code: "PROVIDER_AUTH_MISSING",
      message: "No delegated token was found for adapter validation.",
      error_class: "ProviderAuthError",
      retryable: false,
      http_status: 401,
    },
  });
}

describe("RunDashboard run controls, failures, and deep links", () => {

  it("keeps the failed source run visible with an error when creating the retry run fails", async () => {
    const user = userEvent.setup();
    vi.mocked(api.run).mockResolvedValue(failedDetail());
    vi.mocked(api.retryFailed).mockRejectedValueOnce(new Error("retry request failed"));
    renderDashboard("/runs/run_1");
    expect(await screen.findByRole("heading", { level: 1, name: "UI benchmark" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /^Retry failed queries$/ }));
    expect(await screen.findByText("Retry run was not created")).toBeInTheDocument();
    expect(screen.getByText("retry request failed")).toBeInTheDocument();
    expect(screen.getByTestId("location")).toHaveTextContent("/runs/run_1");
  });

  it("labels a query-subset run as not a full-dataset benchmark", async () => {
    const detail = makeRunDetail();
    detail.run.config.query_ids = ["q1", "q1"];
    detail.dataset.stats.queries = 27;
    vi.mocked(api.run).mockResolvedValue(detail);
    renderDashboard("/runs/run_1");
    expect(await screen.findByRole("heading", { level: 1, name: "UI benchmark" })).toBeInTheDocument();
    expect(screen.getByText("This run evaluates a selected query subset")).toBeInTheDocument();
    expect(screen.getByText(/It evaluates 1 of 27 dataset queries/)).toBeInTheDocument();
    expect(screen.getByText(/this is not a full-dataset benchmark/)).toBeInTheDocument();
    expect(screen.getByText(/Comparisons\s+include only completed queries shared by both sides/)).toBeInTheDocument();
  });

  it("offers a new-run retry for terminal failures, warns about repeated calls, and navigates to the new run", async () => {
    const user = userEvent.setup();
    vi.mocked(api.run).mockResolvedValue(failedDetail());
    vi.mocked(api.retryFailed).mockResolvedValue({
      ok: true,
      run_id: "run_2",
      source_run_id: "run_1",
      job_id: "job_2",
      status: "queued",
      run_status: "pending",
      query_ids: ["q1", "q2"],
      query_count: 2,
      provider_calls: 2,
    });
    renderDashboard("/runs/run_1");
    expect(await screen.findByRole("heading", { level: 1, name: "UI benchmark" })).toBeInTheDocument();
    expect(screen.getByText(/queries have at least one failed provider/)).toBeInTheDocument();
    expect(screen.getByText(/original run and its evidence remain unchanged/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /^Retry failed queries$/ }));
    expect(api.retryFailed).toHaveBeenCalledWith("run_1");
    await waitFor(() => expect(screen.getByTestId("location")).toHaveTextContent("/runs/run_2"));
  });

  it("does not label a query_ids selection that covers every dataset query", async () => {
    const detail = makeRunDetail();
    detail.run.config.query_ids = ["q1"];
    detail.dataset.stats.queries = 1;
    vi.mocked(api.run).mockResolvedValue(detail);
    renderDashboard("/runs/run_1");
    expect(await screen.findByRole("heading", { level: 1, name: "UI benchmark" })).toBeInTheDocument();
    expect(screen.queryByText("This run evaluates a selected query subset")).not.toBeInTheDocument();
    expect(screen.queryByText(/this is not a full-dataset benchmark/)).not.toBeInTheDocument();
  });

  it("does not offer retry when a completed run has no failed calls", async () => {
    vi.mocked(api.run).mockResolvedValue(makeRunDetail());
    renderDashboard("/runs/run_1");
    expect(await screen.findByRole("heading", { level: 1, name: "UI benchmark" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^Retry failed queries$/ })).not.toBeInTheDocument();
    expect(screen.queryByText("Retrying failed queries creates a new run")).not.toBeInTheDocument();
  });
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders the Query Explorer and reachable error diagnostics when every call failed", async () => {
    const user = userEvent.setup();
    vi.mocked(api.run).mockResolvedValue(failedDetail());
    vi.mocked(api.queryDetail).mockResolvedValue(failedQueryDetail());
    renderDashboard("/runs/run_1");

    expect(await screen.findByRole("heading", { level: 1, name: "UI benchmark" })).toBeInTheDocument();
    expect(screen.getByText("Every attempted provider call failed")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Query explorer" })).toBeInTheDocument();
    expect(screen.getAllByText("failed · PROVIDER_AUTH_MISSING")).toHaveLength(2);
    const inspectButtons = screen.getAllByRole("button", { name: /^Inspect query:/ });
    expect(inspectButtons).toHaveLength(2);
    expect(screen.queryByRole("button", { name: "Resume" })).not.toBeInTheDocument();

    await user.click(inspectButtons[0]);
    await waitFor(() =>
      expect(api.queryDetail).toHaveBeenCalledWith("run_1", "q1", expect.any(AbortSignal)),
    );
    expect(await screen.findByRole("dialog", { name: "Query inspector" })).toBeInTheDocument();
    expect(await screen.findByText("PROVIDER_AUTH_MISSING · ProviderAuthError")).toBeInTheDocument();
    expect(screen.getByText("No delegated token was found for adapter validation.")).toBeInTheDocument();
    expect(screen.getByTestId("location")).toHaveTextContent("/runs/run_1?query=q1");
  });

  it("shows Resume only for paused runs, never for pending/queued runs", async () => {
    vi.mocked(api.run).mockResolvedValueOnce(
      makeRunDetail({
        status: "pending",
        counts: { pending: 2, running: 0, completed: 0, failed: 0, cancelled: 0 },
        queryResults: [makeQueryRow({ queryId: "q1", status: "pending" }), makeQueryRow({ queryId: "q2", status: "pending" })],
      }),
    );
    const pending = renderDashboard("/runs/run_1");
    expect(await screen.findByRole("heading", { level: 1, name: "UI benchmark" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Benchmark queued" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Resume" })).not.toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Cancel" }).length).toBeGreaterThan(0);
    pending.unmount();

    vi.mocked(api.run).mockResolvedValueOnce(
      makeRunDetail({
        status: "paused",
        counts: { pending: 2, running: 0, completed: 0, failed: 0, cancelled: 0 },
        queryResults: [makeQueryRow({ queryId: "q1", status: "pending" }), makeQueryRow({ queryId: "q2", status: "pending" })],
      }),
    );
    renderDashboard("/runs/run_1");
    expect(await screen.findByRole("heading", { level: 1, name: "UI benchmark" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Execution paused — pending work is retained" })).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Resume" }).length).toBeGreaterThan(0);
  });

  it("opens a query inspector from ?query=, drops it and the launch token on close, and records the next inspection", async () => {
    const user = userEvent.setup();
    vi.mocked(api.run).mockResolvedValue(failedDetail());
    vi.mocked(api.queryDetail).mockResolvedValue(failedQueryDetail());
    renderDashboard("/runs/run_1?query=q2&token=launch-secret");

    expect(await screen.findByRole("dialog", { name: "Query inspector" })).toBeInTheDocument();
    await waitFor(() =>
      expect(api.queryDetail).toHaveBeenCalledWith("run_1", "q2", expect.any(AbortSignal)),
    );
    expect(screen.getByTestId("location")).toHaveTextContent("/runs/run_1?query=q2&token=launch-secret");

    await user.click(screen.getByRole("button", { name: "Close query inspector" }));
    await waitFor(() => expect(screen.getByTestId("location")).toHaveTextContent(/^\/runs\/run_1$/));
    expect(screen.getByTestId("location").textContent).not.toContain("token=");

    const inspectButtons = await screen.findAllByRole("button", { name: /^Inspect query:/ });
    await user.click(inspectButtons[0]);
    await waitFor(() =>
      expect(api.queryDetail).toHaveBeenCalledWith("run_1", "q1", expect.any(AbortSignal)),
    );
    expect(screen.getByTestId("location")).toHaveTextContent(/^\/runs\/run_1\?query=q1$/);
  });

  it("shows observed call throughput with its timing-window caveat", async () => {
    const user = userEvent.setup();
    const detail = makeRunDetail();
    detail.providers[0].throughput = {
      window_seconds: 4,
      completed_calls_per_second: 0.25,
      terminal_calls_per_second: 0.5,
      completed_calls_in_window: 1,
      terminal_calls_in_window: 2,
      definition: "Observed terminal-call throughput; not an intrinsic provider limit.",
    };
    vi.mocked(api.run).mockResolvedValue(detail);
    renderDashboard("/runs/run_1");
    expect(await screen.findByRole("heading", { level: 1, name: "UI benchmark" })).toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: "Reliability & cost" }));
    const table = await screen.findByRole("table", { name: "Observed call throughput by provider" });
    const row = within(table).getByRole("row", { name: /BM25 baseline/ });
    expect(within(row).getByText("4.000 s")).toBeInTheDocument();
    expect(within(row).getByText("0.25")).toBeInTheDocument();
    expect(within(row).getByText("0.50")).toBeInTheDocument();
    expect(within(table).getAllByText("2")).toHaveLength(1);
    expect(screen.getByText(/not an intrinsic provider limit/)).toBeInTheDocument();
  });

  it("shows grouped failure diagnostics without claiming failed calls are zero-quality results", async () => {
    const user = userEvent.setup();
    const detail = failedDetail();
    detail.providers[0].failure_breakdown = {
      failed_calls: 3,
      categories: [
        { code: "PROVIDER_AUTH_MISSING", error_class: "ProviderAuthError", retryable: false, count: 2 },
        { code: "PROVIDER_RATE_LIMITED", error_class: "ProviderRateLimitError", retryable: true, count: 1 },
      ],
    };
    vi.mocked(api.run).mockResolvedValue(detail);
    renderDashboard("/runs/run_1");
    expect(await screen.findByRole("heading", { level: 1, name: "UI benchmark" })).toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: "Reliability & cost" }));
    expect(await screen.findByRole("heading", { name: "Failure breakdown" })).toBeInTheDocument();
    const table = screen.getByRole("table", { name: "Failed-call categories by provider" });
    const authRow = within(table).getByRole("row", { name: /PROVIDER_AUTH_MISSING/ });
    expect(within(authRow).getByText("ProviderAuthError")).toBeInTheDocument();
    expect(within(authRow).getByText("non-retryable")).toBeInTheDocument();
    expect(within(authRow).getByText("2")).toBeInTheDocument();
    expect(within(authRow).getByText(/delegated permissions, tenant consent/)).toBeInTheDocument();
    expect(within(table).getByText("PROVIDER_RATE_LIMITED")).toBeInTheDocument();
    expect(screen.getByText(/full messages\s+and per-query context remain in the Query explorer/i)).toBeInTheDocument();
  });

  it("states when a run has no failed calls in the Failure breakdown", async () => {
    const user = userEvent.setup();
    vi.mocked(api.run).mockResolvedValue(makeRunDetail());
    renderDashboard("/runs/run_1");
    expect(await screen.findByRole("heading", { level: 1, name: "UI benchmark" })).toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: "Reliability & cost" }));
    expect(await screen.findByText("No failed calls were recorded for this run.")).toBeInTheDocument();
  });
});


describe("RunDashboard threshold sensitivity", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("shows the auxiliary threshold-sensitivity caveat and provider metric table", async () => {
    vi.mocked(api.run).mockResolvedValue(makeRunDetail());
    vi.mocked(api.runThresholdSensitivity).mockResolvedValue({
      ok: true,
      run_id: "run_1",
      primary_relevance_threshold: 1,
      k: 5,
      method: "completed-responses-only auxiliary recomputation",
      caveat: "Recomputed from persisted completed responses; failed calls are excluded and this is not an intent-to-treat primary metric.",
      thresholds: [
        {
          threshold: 1,
          is_primary_threshold: true,
          providers: [
            {
              provider_id: "local-bm25",
              queries_completed: 27,
              metrics: {
                "ndcg@5": { mean: 0.75, ci_low: 0.6, ci_high: 0.85, n: 27, missing: 0 },
              },
            },
          ],
        },
      ],
    });
    const user = userEvent.setup();
    renderDashboard("/runs/run_1");
    const summary = await screen.findByText("Threshold sensitivity (auxiliary)");
    expect(api.runThresholdSensitivity).not.toHaveBeenCalled();
    await user.click(summary);
    expect(await screen.findByText(/Recomputed from persisted completed responses/)).toBeInTheDocument();
    expect(screen.getByText("1 (primary)")).toBeInTheDocument();
    expect(screen.getByText(/ndcg@5 .*n=27/)).toBeInTheDocument();
    expect(api.runThresholdSensitivity).toHaveBeenCalledWith("run_1", expect.anything());
  });
});


describe("RunDashboard coverage labelling", () => {
  it("labels coverage as cross-query set-union micro coverage, not per-query recall", async () => {
    vi.mocked(api.run).mockResolvedValue(makeRunDetail());
    renderDashboard("/runs/run_1");
    expect(await screen.findByText(/Coverage is cross-query set-union micro coverage/)).toBeInTheDocument();
    expect(screen.getByText(/not a per-query recall mean/)).toBeInTheDocument();
    expect(screen.getByText(/swapped between queries/)).toBeInTheDocument();
  });
});


describe("RunDashboard R-Precision chart metric", () => {
  it("exposes capped R-Precision and plots its summary after selecting the tab", async () => {
    const user = userEvent.setup();
    const detail = makeRunDetail();
    detail.providers[0].metrics["r_precision@5"] = makeMetric({
      key: "r_precision@5",
      name: "r_precision",
      value: 0.6,
      mean: 0.6,
      definition: "Capped R-Precision@K: precision among the top min(R, K) ranked slots.",
    });
    vi.mocked(api.run).mockResolvedValue(detail);
    renderDashboard("/runs/run_1");
    await screen.findByRole("heading", { level: 1, name: "UI benchmark" });
    await user.click(screen.getByRole("tab", { name: "R-Precision" }));
    expect(screen.getByText("R-Precision@5 by provider")).toBeInTheDocument();
    expect(screen.getByText(/Capped R-Precision@K: precision among the top min\(R, K\)/)).toBeInTheDocument();
  });
});


describe("RunDashboard capped recall chart metric", () => {
  it("exposes capped recall and plots its summary after selecting the tab", async () => {
    const user = userEvent.setup();
    const detail = makeRunDetail();
    detail.providers[0].metrics["capped_recall@5"] = makeMetric({
      key: "capped_recall@5",
      name: "capped_recall",
      value: 0.8,
      mean: 0.8,
      definition: "Relevant documents in top K divided by min(R, K).",
    });
    vi.mocked(api.run).mockResolvedValue(detail);
    renderDashboard("/runs/run_1");
    await screen.findByRole("heading", { level: 1, name: "UI benchmark" });
    await user.click(screen.getByRole("tab", { name: "Capped recall" }));
    expect(screen.getByText("Capped recall@5 by provider")).toBeInTheDocument();
    expect(screen.getByText(/recall normalized to the maximum attainable at this K/)).toBeInTheDocument();
  });
});
