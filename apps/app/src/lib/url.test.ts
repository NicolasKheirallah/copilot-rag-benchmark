import { describe, expect, it } from "vitest";
import { searchParamsWithQuery } from "./url";

describe("searchParamsWithQuery", () => {
  it("adds and removes the inspected query while preserving unrelated params", () => {
    const opened = searchParamsWithQuery(new URLSearchParams("tab=costs&query=old"), "new-query");
    expect(opened.get("query")).toBe("new-query");
    expect(opened.get("tab")).toBe("costs");

    const closed = searchParamsWithQuery(opened, null);
    expect(closed.has("query")).toBe(false);
    expect(closed.get("tab")).toBe("costs");
  });

  it("never reintroduces a launch token into the address bar", () => {
    const next = searchParamsWithQuery(
      new URLSearchParams("token=secret-launch-token&query=q1"),
      "q2",
    );
    expect(next.has("token")).toBe(false);
    expect(next.toString()).toBe("query=q2");
  });
});
