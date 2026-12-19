import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import {
  buildLatencyChartData,
  buildTrendChart,
  MetricTrendChart,
  PerformanceTrendChart,
  type TrendPoint,
} from "./charts";

const mixedKPoints: TrendPoint[] = [
  {
    run_id: "run_5",
    run_name: "Baseline at five",
    created_at: "2026-01-01T10:00:00Z",
    provider_id: "local-bm25",
    provider_key: "local-bm25",
    execution_mode: "local",
    k: 5,
    provider_name: "BM25 baseline",
    value: 0.8,
  },
  {
    run_id: "run_5",
    run_name: "Baseline at five",
    created_at: "2026-01-01T10:00:00Z",
    provider_id: "local-hybrid",
    provider_key: "local-hybrid",
    execution_mode: "local",
    k: 5,
    provider_name: "Hybrid RRF baseline",
    value: 0.7,
  },
  {
    run_id: "run_10",
    run_name: "Baseline at ten",
    created_at: "2026-01-02T10:00:00Z",
    provider_id: "local-bm25",
    provider_key: "local-bm25",
    execution_mode: "local",
    k: 10,
    provider_name: "BM25 baseline",
    value: 0.9,
  },
  {
    run_id: "run_10",
    run_name: "Baseline at ten",
    created_at: "2026-01-02T10:00:00Z",
    provider_id: "local-hybrid",
    provider_key: "local-hybrid",
    execution_mode: "local",
    k: 10,
    provider_name: "Hybrid RRF baseline",
    value: 0.85,
  },
];

describe("trend chart series identity", () => {
  it("keeps runs with different top-K on separate series instead of joining them", () => {
    const { rows, series } = buildTrendChart(mixedKPoints);
    expect(series.map((item) => item.label)).toEqual([
      "BM25 baseline (local) · k=5",
      "Hybrid RRF baseline (local) · k=5",
      "BM25 baseline (local) · k=10",
      "Hybrid RRF baseline (local) · k=10",
    ]);
    expect(new Set(series.map((item) => item.id)).size).toBe(4);
    expect(rows).toHaveLength(2);
    expect(rows[0][series[0].key]).toBe(0.8);
    expect(rows[0][series[2].key]).toBeNull();
    expect(rows[1][series[0].key]).toBeNull();
    expect(rows[1][series[2].key]).toBe(0.9);
    expect(rows[1][series[3].key]).toBe(0.85);
  });

  it("separates the same provider across execution modes and disambiguates distinct provider ids", () => {
    const modePoints: TrendPoint[] = [
      {
        run_id: "run_live",
        run_name: "Live run",
        created_at: "2026-01-01T10:00:00Z",
        provider_id: "copilot-retrieval",
        provider_key: "copilot-retrieval",
        execution_mode: "live",
        k: 5,
        provider_name: "M365 Copilot Retrieval",
        value: 0.71,
      },
      {
        run_id: "run_fixture",
        run_name: "Fixture run",
        created_at: "2026-01-02T10:00:00Z",
        provider_id: "copilot-retrieval",
        provider_key: "copilot-retrieval",
        execution_mode: "fixture",
        k: 5,
        provider_name: "M365 Copilot Retrieval",
        value: 0.42,
      },
      {
        run_id: "run_a",
        run_name: "Custom A",
        created_at: "2026-01-03T10:00:00Z",
        provider_id: "graph-search-a",
        execution_mode: "live",
        k: 5,
        provider_name: "Custom search",
        value: 0.5,
      },
      {
        run_id: "run_b",
        run_name: "Custom B",
        created_at: "2026-01-04T10:00:00Z",
        provider_id: "graph-search-b",
        execution_mode: "live",
        k: 5,
        provider_name: "Custom search",
        value: 0.6,
      },
    ];
    const { series } = buildTrendChart(modePoints);
    const labels = series.map((item) => item.label);
    expect(labels).toContain("M365 Copilot Retrieval · k=5");
    expect(labels).toContain("M365 Copilot Retrieval (fixture) · k=5");
    expect(labels).toContain("Custom search · k=5 · graph-search-a");
    expect(labels).toContain("Custom search · k=5 · graph-search-b");
    expect(new Set(labels).size).toBe(4);
  });

  it("labels both accessible data-table columns with the separated series", () => {
    const { container } = render(
      <MetricTrendChart
        title="nDCG over recent runs, by provider and top-K"
        description="Separate series."
        points={mixedKPoints}
      />,
    );
    const headers = [...container.querySelectorAll(".chart-table thead th")].map((node) => node.textContent);
    expect(headers).toEqual([
      "Run",
      "BM25 baseline (local) · k=5",
      "Hybrid RRF baseline (local) · k=5",
      "BM25 baseline (local) · k=10",
      "Hybrid RRF baseline (local) · k=10",
    ]);
    const firstRow = [...container.querySelectorAll(".chart-table tbody tr:first-child td")].map(
      (node) => node.textContent,
    );
    expect(firstRow.slice(1)).toEqual(["0.800", "0.700", "—", "—"]);
  });

  it("applies the same series separation to latency trends", () => {
    const { container } = render(
      <PerformanceTrendChart
        title="p95 latency by provider and top-K"
        description="Separate series."
        points={mixedKPoints.map((point) => ({ ...point, value: point.value === null ? null : point.value * 100 }))}
      />,
    );
    const headers = [...container.querySelectorAll(".chart-table thead th")].map((node) => node.textContent);
    expect(headers).toHaveLength(5);
    expect(headers[1]).toBe("BM25 baseline (local) · k=5");
    expect(headers[4]).toBe("Hybrid RRF baseline (local) · k=10");
  });

  it("formats a throughput trend with custom calls/s labels and caveat", () => {
    const { container } = render(
      <PerformanceTrendChart
        title="Observed calls per second"
        description="Separate throughput series."
        points={mixedKPoints.map((point, index) => ({ ...point, value: index === 0 ? 0.25 : null }))}
        formatValue={(value) => (value === null ? "—" : `${value.toFixed(2)} calls/s`)}
        unitLabel="Unit: calls/s"
        valueDescription="Observed-window throughput; not an intrinsic provider limit."
        dataCaption="Observed calls per second per run."
      />,
    );
    expect(container.textContent).toContain("Unit: calls/s");
    expect(container.textContent).toContain("Observed-window throughput; not an intrinsic provider limit.");
    expect(container.textContent).toContain("0.25 calls/s");
    expect(container.textContent).not.toContain("p95 client call latency");
  });
});


describe("ProviderLatencyChart data", () => {
  it("retains null latency percentiles instead of drawing them as zero-ms bars", () => {
    const data = [
      { name: "BM25 baseline", p50_ms: null, p95_ms: null },
      { name: "Hybrid RRF baseline", p50_ms: 0, p95_ms: 8.5 },
    ];
    const chartData = buildLatencyChartData(data);
    expect(chartData[0]).toEqual({ name: "BM25 baseline", p50_ms: null, p95_ms: null });
    expect(chartData[1]).toEqual({ name: "Hybrid RRF baseline", p50_ms: 0, p95_ms: 8.5 });
  });
});
