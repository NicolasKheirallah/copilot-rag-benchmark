import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { SeedDemoAction } from "./SeedDemoAction";

vi.mock("../api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api/client")>();
  return {
    ...actual,
    api: { ...actual.api, createDemoDataset: vi.fn() },
  };
});

function renderAction() {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } });
  return {
    client,
    ...render(
      <QueryClientProvider client={client}>
        <SeedDemoAction />
      </QueryClientProvider>,
    ),
  };
}

describe("SeedDemoAction", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("calls the demo endpoint and invalidates the overview and dataset queries for refetch", async () => {
    const user = userEvent.setup();
    vi.mocked(api.createDemoDataset).mockResolvedValue({
      ok: true,
      demo_dataset: "synthetic-enterprise@1.0.0",
      demo_created: true,
      demo_synthetic: true,
      demo_seed: 20260717,
    });
    const { client } = renderAction();
    const invalidate = vi.spyOn(client, "invalidateQueries");
    await user.click(screen.getByRole("button", { name: "Load synthetic demo dataset" }));
    await waitFor(() => expect(api.createDemoDataset).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(invalidate).toHaveBeenCalledWith({ queryKey: ["overview"] }));
    expect(invalidate).toHaveBeenCalledWith({ queryKey: ["datasets"] });
  });

  it("shows a failure message and keeps the button available for retry", async () => {
    const user = userEvent.setup();
    vi.mocked(api.createDemoDataset).mockRejectedValue(new Error("write denied"));
    renderAction();
    await user.click(screen.getByRole("button", { name: "Load synthetic demo dataset" }));
    expect(await screen.findByText("Could not load the synthetic demo")).toBeInTheDocument();
    expect(screen.getByText("write denied")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Load synthetic demo dataset" })).toBeEnabled();
  });
});
