import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { WorkspaceGate } from "./WorkspaceGate";

vi.mock("../api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api/client")>();
  return {
    ...actual,
    api: {
      ...actual.api,
      workspaceStatus: vi.fn(),
      initializeWorkspace: vi.fn(),
    },
  };
});

function renderGate() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <WorkspaceGate>
        <div>Workspace app content</div>
      </WorkspaceGate>
    </QueryClientProvider>,
  );
}

function uninitialized() {
  return { ok: true, initialized: false, workspace: "/tmp/crab-first-run", version: "0.1.0" };
}

function initialized() {
  return { ok: true, initialized: true, workspace: "/tmp/crab-first-run", version: "0.1.0" };
}

describe("WorkspaceGate", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("blocks uninitialized routes and creates a demo workspace through the authenticated API", async () => {
    const user = userEvent.setup();
    vi.mocked(api.workspaceStatus).mockResolvedValueOnce(uninitialized()).mockResolvedValueOnce(initialized());
    vi.mocked(api.initializeWorkspace).mockResolvedValue({
      ok: true,
      workspace: "/tmp/crab-first-run",
      initialized: true,
      already_initialized: false,
      demo_created: true,
    });
    renderGate();

    expect(await screen.findByRole("heading", { name: "Set up this local workspace" })).toBeInTheDocument();
    expect(screen.queryByText("Workspace app content")).not.toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: /Seed the deterministic synthetic/ })).toBeChecked();

    await user.click(screen.getByRole("button", { name: "Create workspace with demo data" }));

    expect(api.initializeWorkspace).toHaveBeenCalledWith({ seed_demo: true });
    expect(await screen.findByText("Workspace app content")).toBeInTheDocument();
  });

  it("lets the user create an empty workspace instead of seeding the demo", async () => {
    const user = userEvent.setup();
    vi.mocked(api.workspaceStatus).mockResolvedValue(uninitialized());
    vi.mocked(api.initializeWorkspace).mockResolvedValue({
      ok: true,
      workspace: "/tmp/crab-first-run",
      initialized: true,
      already_initialized: false,
    });
    renderGate();

    const checkbox = await screen.findByRole("checkbox", { name: /Seed the deterministic synthetic/ });
    await user.click(checkbox);
    expect(checkbox).not.toBeChecked();
    await user.click(screen.getByRole("button", { name: "Create empty workspace" }));
    await waitFor(() => expect(api.initializeWorkspace).toHaveBeenCalledWith({ seed_demo: false }));
  });

  it("renders the setup failure message and leaves retry available after an initialize error", async () => {
    const user = userEvent.setup();
    vi.mocked(api.workspaceStatus).mockResolvedValue(uninitialized());
    vi.mocked(api.initializeWorkspace).mockRejectedValue(new Error("disk is full"));
    renderGate();

    await user.click(await screen.findByRole("button", { name: "Create workspace with demo data" }));
    expect(await screen.findByText("Workspace setup failed")).toBeInTheDocument();
    expect(screen.getByText("disk is full")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Create workspace with demo data" })).toBeEnabled();
  });
});
