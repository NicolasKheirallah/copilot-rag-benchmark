import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { SessionGate } from "./SessionGate";

describe("SessionGate", () => {
  it("shows the reconnect explanation after a rejected session and attaches a trimmed replacement token", async () => {
    const user = userEvent.setup();
    const onAttach = vi.fn();
    render(
      <SessionGate
        notice="The local engine rejected this tab's session token (HTTP 401)."
        onAttach={onAttach}
      />,
    );

    expect(screen.getByRole("alert")).toHaveTextContent("rejected this tab's session token");
    expect(screen.getByText("Local session needs to be reattached")).toBeInTheDocument();

    await user.type(screen.getByLabelText("Local session token"), "  fresh-token  ");
    await user.click(screen.getByRole("button", { name: "Attach local session" }));
    expect(onAttach).toHaveBeenCalledWith("fresh-token");
  });

  it("rejects an empty token without calling onAttach and shows no alert by default", async () => {
    const user = userEvent.setup();
    const onAttach = vi.fn();
    render(<SessionGate onAttach={onAttach} />);

    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Attach local session" }));
    expect(onAttach).not.toHaveBeenCalled();
    expect(screen.getByText("Enter the session token from the local engine launch URL.")).toBeInTheDocument();
  });
});
