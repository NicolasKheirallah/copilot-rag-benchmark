import { describe, expect, it } from "vitest";
import {
  clampText,
  formatCi,
  errorRemediation,
  formatDuration,
  formatMetric,
  formatMs,
  formatPercent,
  formatSigned,
  humanizeCategory,
  humanizeKey,
  isActiveStatus,
  isTerminalStatus,
  metricValue,
  newestFirst,
  providerColor,
  runProgressRevision,
  runStatusLabel,
  runStatusTone,
} from "./format";
import type { MetricSummary, RunStatus } from "../api/types";

const metric = (overrides: Partial<MetricSummary> = {}): MetricSummary => ({
  key: "ndcg@5",
  name: "ndcg",
  value: 0.8,
  mean: 0.8,
  ci_low: 0.7,
  ci_high: 0.9,
  n: 27,
  missing: 0,
  unit: "0–1",
  definition: "definition",
  higher_is_better: true,
  ...overrides,
});

describe("metric display", () => {
  it("formats finite values and keeps zero distinct from missing", () => {
    expect(formatMetric(0.12345)).toBe("0.123");
    expect(formatMetric(0.12345, 2)).toBe("0.12");
    expect(formatMetric(0)).toBe("0.000");
    expect(formatMetric(null)).toBe("—");
    expect(formatMetric(undefined)).toBe("—");
    expect(formatMetric(Number.NaN)).toBe("—");
    expect(formatMetric(Number.POSITIVE_INFINITY)).toBe("—");
  });

  it("formats signed differences with an explicit plus and Unicode minus", () => {
    expect(formatSigned(0.02)).toBe("+0.020");
    expect(formatSigned(-0.02)).toBe("−0.020");
    expect(formatSigned(0)).toBe("0.000");
    expect(formatSigned(null)).toBe("—");
  });

  it("formats percentages and milliseconds without inventing values", () => {
    expect(formatPercent(0.125)).toBe("12.5%");
    expect(formatPercent(0)).toBe("0.0%");
    expect(formatPercent(null)).toBe("—");
    expect(formatMs(12.34)).toBe("12.3 ms");
    expect(formatMs(123.6)).toBe("124 ms");
    expect(formatMs(1500)).toBe("1.50 s");
    expect(formatMs(null)).toBe("—");
  });

  it("formats durations across second, minute and hour boundaries", () => {
    expect(formatDuration(0.04)).toBe("0.0 s");
    expect(formatDuration(9.54)).toBe("9.5 s");
    expect(formatDuration(10)).toBe("10 s");
    expect(formatDuration(61)).toBe("1m 1s");
    expect(formatDuration(3661)).toBe("1h 1m");
    expect(formatDuration(null)).toBe("—");
  });

  it("formats confidence intervals only when both bounds exist", () => {
    expect(formatCi(metric())).toBe("0.800 [0.700, 0.900]");
    expect(formatCi(metric({ ci_low: null, ci_high: null }))).toBe("0.800");
    expect(formatCi(metric({ value: null, ci_low: null, ci_high: null }))).toBe("—");
    expect(formatCi(undefined)).toBe("—");
    expect(formatCi(metric({ ci_low: 0, ci_high: 0 }))).toBe("0.800 [0.000, 0.000]");
  });

  it("looks metric values up by exact K suffix", () => {
    const metrics = { "ndcg@5": metric(), "recall@5": metric({ key: "recall@5", value: 0.5 }) };
    expect(metricValue(metrics, "ndcg", 5)?.value).toBe(0.8);
    expect(metricValue(metrics, "recall", 5)?.value).toBe(0.5);
    expect(metricValue(metrics, "ndcg", 10)).toBeUndefined();
    expect(metricValue(metrics, "precision", 5)).toBeUndefined();
  });
});

describe("labels and run status", () => {
  it("humanizes known metric keys and category names", () => {
    expect(humanizeKey("ndcg@10")).toBe("nDCG@10");
    expect(humanizeKey("missing_source_rate")).toBe("Missing-source rate");
    expect(humanizeKey("custom_metric")).toBe("custom_metric");
    expect(humanizeCategory("multi-hop")).toBe("Multi Hop");
    expect(humanizeCategory("temporal_trap")).toBe("Temporal Trap");
    expect(humanizeCategory("")).toBe("");
  });

  it("distinguishes active, terminal, and error states", () => {
    const active: RunStatus[] = ["pending", "running", "paused", "cancelling"];
    const terminal: RunStatus[] = ["completed", "completed_with_errors", "failed", "cancelled"];
    for (const status of active) {
      expect(isActiveStatus(status)).toBe(true);
      expect(isTerminalStatus(status)).toBe(false);
    }
    for (const status of terminal) {
      expect(isActiveStatus(status)).toBe(false);
      expect(isTerminalStatus(status)).toBe(true);
    }
    expect(runStatusTone("completed")).toBe("success");
    expect(runStatusTone("completed_with_errors")).toBe("warning");
    expect(runStatusTone("failed")).toBe("danger");
    expect(runStatusTone("running")).toBe("brand");
    expect(runStatusLabel("pending")).toBe("Queued");
    expect(runStatusLabel("completed_with_errors")).toBe("Completed with errors");
    expect(runStatusLabel("cancelling")).toBe("Cancelling");
  });

  it("cycles chart colors deterministically and handles empty text safely", () => {
    expect(providerColor(0)).toBe(providerColor(6));
    expect(providerColor(1)).not.toBe(providerColor(0));
    expect(clampText("short", 10)).toBe("short");
    expect(clampText("abcdefghij", 10)).toBe("abcdefghij");
    expect(clampText("abcdefghijk", 10)).toBe("abcdefghi…");
    expect(clampText("", 10)).toBe("");
  });

  it("sorts a copy newest-first without mutating caller order", () => {
    const original = [
      { id: "old", created_at: "2026-01-01T00:00:00Z" },
      { id: "new", created_at: "2026-03-01T00:00:00Z" },
      { id: "mid", created_at: "2026-02-01T00:00:00Z" },
    ];
    const sorted = newestFirst(original);
    expect(sorted.map((item) => item.id)).toEqual(["new", "mid", "old"]);
    expect(original.map((item) => item.id)).toEqual(["old", "new", "mid"]);
    expect(sorted).not.toBe(original);
  });

  it("changes the run progress revision when status, completed, or failed counts change", () => {
    const running = { status: "running", completed_items: 4, failed_items: 0 };
    expect(runProgressRevision(running)).toBe("running:4:0");
    expect(runProgressRevision({ ...running, completed_items: 5 })).not.toBe(runProgressRevision(running));
    expect(runProgressRevision({ ...running, failed_items: 1 })).not.toBe(runProgressRevision(running));
    expect(runProgressRevision({ ...running, status: "completed" })).not.toBe(runProgressRevision(running));
    expect(runProgressRevision({ ...running })).toBe("running:4:0");
  });
});


describe("errorRemediation", () => {
  it("gives provider-specific guidance for known codes and an honest fallback for unknown codes", () => {
    expect(errorRemediation("PROVIDER_RATE_LIMITED")).toContain("Retry-After");
    expect(errorRemediation("PROVIDER_AUTH_MISSING")).toContain("tenant consent");
    expect(errorRemediation("FIXTURE_MISSING")).toContain("fixture mapping");
    expect(errorRemediation("CUSTOM_PLUGIN_ERROR")).toBe(
      "Review the full message and error class; no automatic remedy is inferred for this error code.",
    );
  });
});
