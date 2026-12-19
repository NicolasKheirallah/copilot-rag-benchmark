import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useElapsedSeconds } from "./useElapsedSeconds";

describe("useElapsedSeconds", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("counts while active and resets when inactive", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-12-19T00:00:00Z"));
    const { result, rerender } = renderHook(({ active }) => useElapsedSeconds(active), {
      initialProps: { active: false },
    });
    expect(result.current).toBe(0);
    rerender({ active: true });
    act(() => {
      vi.advanceTimersByTime(2300);
    });
    expect(result.current).toBe(2);
    rerender({ active: false });
    expect(result.current).toBe(0);
  });
});
