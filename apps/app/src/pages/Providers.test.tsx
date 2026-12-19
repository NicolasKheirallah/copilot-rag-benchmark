import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { makeProviderDefinition } from "../test/fixtures";
import { ProvidersPage } from "./Providers";

vi.mock("../api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api/client")>();
  return {
    ...actual,
    api: {
      ...actual.api,
      providers: vi.fn(),
    },
  };
});

describe("Provider Manager readiness fields", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("keeps loaded provider declarations and warns when a background refresh fails", async () => {
    vi.mocked(api.providers)
      .mockResolvedValueOnce({
        ok: true,
        providers: [makeProviderDefinition({ name: "Retained provider declaration" })],
      })
      .mockRejectedValueOnce(new Error("providers refresh failed"));
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={["/providers"]}>
          <Routes>
            <Route path="/providers" element={<ProvidersPage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    expect(await screen.findByRole("article", { name: "Retained provider declaration" })).toBeInTheDocument();
    await act(async () => {
      await queryClient.invalidateQueries({ queryKey: ["providers"] });
    });
    await waitFor(() => expect(api.providers).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("Provider declarations refresh interrupted")).toBeInTheDocument();
    expect(screen.getByRole("article", { name: "Retained provider declaration" })).toBeInTheDocument();
  });

  it("uses runnable_now, live_verified and execution_modes instead of inferring from family", async () => {
    vi.mocked(api.providers).mockResolvedValue({
      ok: true,
      providers: [
        makeProviderDefinition({
          key: "microsoft-ready",
          name: "Microsoft fixture-ready",
          family: "microsoft-365",
          execution_modes: ["fixture"],
          runnable_now: true,
          live_verified: true,
          credential_env: "READY_TOKEN",
          credential_present: true,
        }),
        makeProviderDefinition({
          key: "custom-setup",
          name: "Custom setup required",
          family: "custom-rag",
          execution_modes: ["live"],
          runnable_now: false,
          live_verified: false,
          credential_env: null,
          credential_present: null,
        }),
      ],
    });
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { container } = render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={["/providers"]}>
          <Routes>
            <Route path="/providers" element={<ProvidersPage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );

    const readyCard = await screen.findByRole("article", { name: "Microsoft fixture-ready" });
    expect(within(readyCard).getByText("Runnable now")).toBeInTheDocument();
    expect(within(readyCard).getByText("Fixture mode available")).toBeInTheDocument();
    expect(within(readyCard).queryByText("Live tenant unverified")).not.toBeInTheDocument();
    expect(within(readyCard).getByText("READY_TOKEN")).toBeInTheDocument();

    const setupCard = screen.getByRole("article", { name: "Custom setup required" });
    expect(within(setupCard).getByText("Setup required")).toBeInTheDocument();
    expect(within(setupCard).getByText("Live tenant unverified")).toBeInTheDocument();
    expect(within(setupCard).queryByText("Local baseline")).not.toBeInTheDocument();
    expect(within(setupCard).queryByText("Fixture mode available")).not.toBeInTheDocument();
    expect(container.textContent).toContain("1 provider runnable now");
  });
});
