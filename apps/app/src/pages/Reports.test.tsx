import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { makeRunListItem } from "../test/fixtures";
import { ReportsPage, reportDownloadFilename } from "./Reports";

vi.mock("../api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api/client")>();
  return {
    ...actual,
    api: {
      ...actual.api,
      runs: vi.fn(),
      reportText: vi.fn(),
    },
  };
});

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((res) => {
    resolve = res;
  });
  return { promise, resolve };
}

describe("Reports active-run refresh", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("regenerates the report when the selected run progresses and never leaves the old preview downloadable", async () => {
    let currentRun = makeRunListItem({ status: "running", completed_items: 10, failed_items: 0, finished_at: null });
    vi.mocked(api.runs).mockImplementation(async () => ({ ok: true, runs: [currentRun] }));
    const secondReport = deferred<string>();
    vi.mocked(api.reportText)
      .mockResolvedValueOnce("<html><body><h1>REPORT GENERATION ONE</h1></body></html>")
      .mockReturnValueOnce(secondReport.promise);

    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { container } = render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={["/reports?run=run_1"]}>
          <Routes>
            <Route path="/reports" element={<ReportsPage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );

    await waitFor(() => expect(api.reportText).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(container.querySelector("iframe.report-preview-frame")).not.toBeNull());
    expect(container.querySelector("iframe.report-preview-frame")?.getAttribute("srcdoc")).toContain(
      "REPORT GENERATION ONE",
    );
    const download = screen.getByRole("button", { name: /Download HTML/ });
    expect(download).toBeEnabled();
    expect(screen.getByText("Interim progress snapshot", { selector: ".fui-Badge" })).toBeInTheDocument();
    expect(screen.getByText(/Interim progress snapshot · /)).toBeInTheDocument();
    expect(screen.getByText(/not final evidence; its download filename includes/)).toBeInTheDocument();
    expect(reportDownloadFilename("run_1", "html", true)).toBe("run_1-interim-report.html");
    expect(reportDownloadFilename("run_1", "html")).toBe("run_1-report.html");

    // Simulate the next runs-list poll observing that the run completed.
    currentRun = makeRunListItem({ status: "completed", completed_items: 54, failed_items: 0 });
    await act(async () => {
      await queryClient.invalidateQueries({ queryKey: ["runs"] });
    });

    await waitFor(() => expect(api.reportText).toHaveBeenCalledTimes(2));
    // While the fresh report generates, the old preview and download are gone.
    expect(container.querySelector("iframe.report-preview-frame")).toBeNull();
    expect(screen.queryByText(/REPORT GENERATION ONE/)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Download HTML/ })).toBeDisabled();
    expect(screen.getByText("Generating HTML report locally…")).toBeInTheDocument();

    await act(async () => {
      secondReport.resolve("<html><body><h1>REPORT GENERATION TWO</h1></body></html>");
    });
    await waitFor(() =>
      expect(container.querySelector("iframe.report-preview-frame")?.getAttribute("srcdoc")).toContain(
        "REPORT GENERATION TWO",
      ),
    );
    expect(screen.getByRole("button", { name: /Download HTML/ })).toBeEnabled();
    expect(screen.queryByText("Interim progress snapshot")).not.toBeInTheDocument();
    expect(vi.mocked(api.reportText).mock.calls[0][0]).toBe("run_1");
    expect(vi.mocked(api.reportText).mock.calls[1][0]).toBe("run_1");
  });
});


describe("Reports manual refresh and evaluation supplement copy", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("refreshes the current report on demand and directs users to the evaluation supplement", async () => {
    vi.mocked(api.runs).mockResolvedValue({
      ok: true,
      runs: [makeRunListItem({ status: "completed", completed_items: 54 })],
    });
    const secondReport = deferred<string>();
    vi.mocked(api.reportText)
      .mockResolvedValueOnce("<html><body><h1>REPORT BEFORE REFRESH</h1></body></html>")
      .mockReturnValueOnce(secondReport.promise);
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { container } = render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={["/reports?run=run_1"]}>
          <Routes>
            <Route path="/reports" element={<ReportsPage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    await waitFor(() => expect(api.reportText).toHaveBeenCalledTimes(1));
    await waitFor(() =>
      expect(container.querySelector("iframe.report-preview-frame")?.getAttribute("srcdoc")).toContain(
        "REPORT BEFORE REFRESH",
      ),
    );
    expect(
      screen.getByText(
        "Stored answer and judge evaluation summaries as a separate supplement (HTML, Markdown and JSON only)",
      ),
    ).toBeInTheDocument();
    const refresh = await screen.findByRole("button", { name: "Refresh report" });
    await userEvent.setup().click(refresh);
    await waitFor(() => expect(api.reportText).toHaveBeenCalledTimes(2));
    expect(screen.getByRole("button", { name: "Refreshing report…" })).toBeDisabled();
    expect(screen.getByRole("button", { name: /Download HTML/ })).toBeDisabled();
    await act(async () => {
      secondReport.resolve("<html><body><h1>REPORT AFTER REFRESH</h1></body></html>");
    });
    await waitFor(() =>
      expect(container.querySelector("iframe.report-preview-frame")?.getAttribute("srcdoc")).toContain(
        "REPORT AFTER REFRESH",
      ),
    );
    expect(screen.getByRole("button", { name: "Refresh report" })).toBeEnabled();
    expect(screen.getByRole("button", { name: /Download HTML/ })).toBeEnabled();
  });
});


describe("Reports failed refresh safety", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("disables download and open for a cached report when the manual refresh fails", async () => {
    vi.mocked(api.runs).mockResolvedValue({
      ok: true,
      runs: [makeRunListItem({ status: "completed", completed_items: 54 })],
    });
    vi.mocked(api.reportText)
      .mockResolvedValueOnce("<html><body><h1>REPORT STILL CACHED</h1></body></html>")
      .mockRejectedValueOnce(new Error("report fetch exploded"));
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={["/reports?run=run_1"]}>
          <Routes>
            <Route path="/reports" element={<ReportsPage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    await waitFor(() => expect(api.reportText).toHaveBeenCalledTimes(1));
    await screen.findByRole("button", { name: "Refresh report" });
    expect(screen.getByRole("button", { name: /Download HTML/ })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Open in tab" })).toBeEnabled();
    await userEvent.setup().click(screen.getByRole("button", { name: "Refresh report" }));
    await waitFor(() => expect(api.reportText).toHaveBeenCalledTimes(2));
    await screen.findByText("report fetch exploded");
    const retainedPreview = screen.getByTitle(/HTML benchmark report/);
    expect(retainedPreview).toBeInTheDocument();
    expect(retainedPreview.getAttribute("srcdoc")).toContain("REPORT STILL CACHED");
    expect(screen.getByRole("button", { name: /Download HTML/ })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Open in tab" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Refresh report" })).toBeEnabled();
  });
});


describe("Reports runs-list retained data", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("keeps the last loaded report-ready run list and warns when its background refresh fails", async () => {
    const run = makeRunListItem({ id: "run_1", name: "Retained reports run", status: "completed", completed_items: 54 });
    vi.mocked(api.runs)
      .mockResolvedValueOnce({ ok: true, runs: [run] })
      .mockRejectedValueOnce(new Error("runs refresh failed"));
    vi.mocked(api.reportText).mockResolvedValue("<html><body>report</body></html>");
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={["/reports"]}>
          <Routes>
            <Route path="/reports" element={<ReportsPage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    expect(await screen.findByRole("option", { name: /Retained reports run/ })).toBeInTheDocument();
    await act(async () => {
      await queryClient.invalidateQueries({ queryKey: ["runs"] });
    });
    await waitFor(() => expect(api.runs).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("Live runs refresh interrupted")).toBeInTheDocument();
    expect(screen.getByRole("option", { name: /Retained reports run/ })).toBeInTheDocument();
  });
});
