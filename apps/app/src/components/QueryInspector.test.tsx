import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { makeQueryDetail } from "../test/fixtures";
import { QueryInspector } from "./QueryInspector";

vi.mock("../api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api/client")>();
  return {
    ...actual,
    api: {
      ...actual.api,
      queryDetail: vi.fn(),
    },
  };
});

describe("QueryInspector active-run refresh", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  function renderInspector(props: { refreshToken?: string; queryId?: string | null }) {
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    return render(
      <QueryClientProvider client={queryClient}>
        <QueryInspector
          runId="run_1"
          queryId={props.queryId === undefined ? "q1" : props.queryId}
          k={5}
          refreshToken={props.refreshToken}
          onClose={vi.fn()}
        />
      </QueryClientProvider>,
    );
  }

  it("refetches when the run progress token advances and replaces pending evidence with the failure", async () => {
    vi.mocked(api.queryDetail)
      .mockResolvedValueOnce(makeQueryDetail({ providerStatus: "running" }))
      .mockResolvedValueOnce(
        makeQueryDetail({
          providerStatus: "failed",
          providerError: {
            code: "PROVIDER_AUTH_MISSING",
            message: "No delegated token was found.",
            error_class: "ProviderAuthError",
            retryable: false,
            http_status: 401,
          },
        }),
      );
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const tree = (refreshToken: string) => (
      <QueryClientProvider client={queryClient}>
        <QueryInspector runId="run_1" queryId="q1" k={5} refreshToken={refreshToken} onClose={vi.fn()} />
      </QueryClientProvider>
    );
    const { rerender } = render(tree("running:0:0:0:1"));

    expect(
      await screen.findByText("No provider response has been checkpointed for this query yet."),
    ).toBeInTheDocument();
    expect(api.queryDetail).toHaveBeenCalledTimes(1);
    expect(api.queryDetail).toHaveBeenCalledWith("run_1", "q1", expect.any(AbortSignal));

    rerender(tree("failed:0:1:0:0"));

    expect(await screen.findByText("PROVIDER_AUTH_MISSING · ProviderAuthError")).toBeInTheDocument();
    expect(await screen.findByText("No delegated token was found.")).toBeInTheDocument();
    expect(screen.getByText(/Next step:/)).toBeInTheDocument();
    expect(screen.getByText(/delegated permissions, tenant consent and token audience/)).toBeInTheDocument();
    expect(screen.queryByText("No provider response has been checkpointed for this query yet.")).not.toBeInTheDocument();
    await waitFor(() => expect(api.queryDetail).toHaveBeenCalledTimes(2));
  });

  it("keeps the last loaded evidence and warns when a refresh-token update fails", async () => {
    vi.mocked(api.queryDetail)
      .mockResolvedValueOnce(makeQueryDetail({ providerStatus: "running" }))
      .mockRejectedValueOnce(new Error("query detail refresh failed"));
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const tree = (refreshToken: string) => (
      <QueryClientProvider client={queryClient}>
        <QueryInspector runId="run_1" queryId="q1" k={5} refreshToken={refreshToken} onClose={vi.fn()} />
      </QueryClientProvider>
    );
    const { rerender } = render(tree("running:0:0:0:1"));
    expect(await screen.findByText("No provider response has been checkpointed for this query yet.")).toBeInTheDocument();

    rerender(tree("failed:0:1:0:0"));
    await waitFor(() => expect(api.queryDetail).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("Query evidence refresh interrupted")).toBeInTheDocument();
    expect(screen.getByText("No provider response has been checkpointed for this query yet.")).toBeInTheDocument();
  });

  it("does not request query detail while the inspector is closed", async () => {
    vi.mocked(api.queryDetail).mockResolvedValue(makeQueryDetail());
    renderInspector({ queryId: null, refreshToken: "running:0" });
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(api.queryDetail).not.toHaveBeenCalled();
  });
});
