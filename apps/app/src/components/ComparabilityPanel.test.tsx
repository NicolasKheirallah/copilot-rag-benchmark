import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ComparabilityPanel } from "./ComparabilityPanel";
import type { ComparabilityCheck, ComparabilityReport } from "../api/types";

const check = (overrides: Partial<ComparabilityCheck>): ComparabilityCheck => ({
  id: "shared_query_set",
  title: "Same queries and judged corpus",
  passed: true,
  severity: "pass",
  impact: "blocks_ranking",
  detail: "All queries use the same corpus, qrels and k=5.",
  remediation: null,
  ...overrides,
});

function report(status: ComparabilityReport["status"]): ComparabilityReport {
  const failed = check({
    id: "result_unit",
    title: "Providers return the same result unit",
    passed: false,
    severity: "warning",
    impact: "blocks_ranking",
    detail: "Result units differ: document vs passage.",
    remediation: "Compare like with like and build passage-level qrels.",
  });
  return {
    status,
    rankings_allowed: false,
    cross_provider: true,
    summary: "Do not present a provider league table for this run.",
    checks: [check({}), failed],
    blockers: [],
    warnings: [failed],
    provider_ids: ["local-bm25", "workiq-retrieval"],
    k: 5,
  };
}

describe("ComparabilityPanel", () => {
  it("always shows a failed check with its remediation and withholds rankings", () => {
    render(<ComparabilityPanel report={report("limited")} />);
    expect(screen.getByText("Comparability")).toBeInTheDocument();
    expect(screen.getByText("Limited comparability")).toBeInTheDocument();
    expect(screen.getByText("Rankings withheld")).toBeInTheDocument();
    expect(screen.getByText("Do not present a provider league table for this run.")).toBeInTheDocument();
    expect(screen.getByText("Providers return the same result unit")).toBeInTheDocument();
    expect(screen.getByText("Result units differ: document vs passage.")).toBeInTheDocument();
    expect(screen.getByText("How to resolve:")).toBeInTheDocument();
    expect(screen.getByText("Compare like with like and build passage-level qrels.")).toBeInTheDocument();
    // Passed checks are still available, grouped behind a <details> disclosure.
    expect(screen.getByText("1 passed check")).toBeInTheDocument();
    expect(screen.getByText("All queries use the same corpus, qrels and k=5.")).toBeInTheDocument();
  });

  it("uses h3 when embedded in a larger page and marks comparable wording", () => {
    render(
      <ComparabilityPanel
        headingLevel="h3"
        report={{
          ...report("comparable"),
          rankings_allowed: true,
          checks: [check({})],
          warnings: [],
          summary: "Providers share the frozen benchmark and result unit.",
        }}
      />,
    );
    expect(screen.getByRole("heading", { level: 3, name: "Comparability" })).toBeInTheDocument();
    expect(screen.getByText("Comparable")).toBeInTheDocument();
    expect(screen.getByText("Rankings allowed within limitations")).toBeInTheDocument();
    expect(screen.getByText("1 passed check")).toBeInTheDocument();
    expect(screen.queryByText("Rankings withheld")).not.toBeInTheDocument();
  });
});
