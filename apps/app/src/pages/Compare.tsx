import { Button, Input, Switch } from "@fluentui/react-components";
import {
  ArrowDownloadRegular,
  ArrowSwapRegular,
  SearchRegular,
} from "@fluentui/react-icons";
import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api, formatApiError } from "../api/client";
import type {
  CompareResponse,
  ComparabilityCheck,
  ComparabilityReport,
  PairedMetricResult,
  RegressionGateDecisionName,
  RunListItem,
} from "../api/types";
import { ComparabilityPanel } from "../components/ComparabilityPanel";
import {
  EmptyBlock,
  ErrorBlock,
  InlineNotice,
  LoadingBlock,
  PageHeader,
  SectionHeader,
  ToneBadge,
} from "../components/ui";
import {
  executionModeLabel,
  formatDateTime,
  formatMetric,
  formatSigned,
  humanizeCategory,
  humanizeKey,
  metricValue,
  runProgressRevision,
} from "../lib/format";
import type { StatusTone } from "../lib/format";

const METRIC_ORDER = [
  "precision",
  "recall",
  "hit_rate",
  "mrr",
  "map",
  "ndcg",
  "duplicate_rate",
  "missing_source_rate",
  "coverage",
];

function metricBase(key: string): string {
  return key.split("@")[0];
}

function sortedMetricKeys(keys: string[]): string[] {
  return [...keys].sort((a, b) => {
    const aIndex = METRIC_ORDER.indexOf(metricBase(a));
    const bIndex = METRIC_ORDER.indexOf(metricBase(b));
    return (aIndex === -1 ? 99 : aIndex) - (bIndex === -1 ? 99 : bIndex) || a.localeCompare(b);
  });
}

function lowerIsBetter(key: string): boolean {
  return ["duplicate_rate", "missing_source_rate"].includes(metricBase(key));
}

function deltaTone(key: string, difference: number | null, rankingsAllowed: boolean): string {
  if (difference === null || Math.abs(difference) < 1e-12 || !rankingsAllowed) return "delta-neutral";
  const better = lowerIsBetter(key) ? difference < 0 : difference > 0;
  return better ? "delta-pos" : "delta-neg";
}

function failureLabel(value: number | null, status: string | undefined): string {
  if (status === "failed") return "failed";
  if (status && status !== "completed") return status;
  if (value === null) return "undefined";
  return formatMetric(value);
}

const GATE_DECISION_LABEL: Record<RegressionGateDecisionName, string> = {
  regression_detected: "Regression detected",
  no_regression_detected: "No regression detected",
  inconclusive: "Inconclusive",
  insufficient_evidence: "Insufficient evidence",
  not_evaluated: "Gate not evaluated",
};

const GATE_DECISION_TONE: Record<RegressionGateDecisionName, StatusTone> = {
  regression_detected: "danger",
  no_regression_detected: "success",
  inconclusive: "warning",
  insufficient_evidence: "warning",
  not_evaluated: "subtle",
};

/**
 * Metrics that actually have paired observations. Micro metrics such as
 * `coverage@K` are reported in each side's summary but are not query-pairable;
 * the engine returns them with `n=0` and null paired statistics, so rendering
 * them in the paired-differences table would show a misleading empty row.
 */
export function pairableMetricEntries(data: CompareResponse): Array<[string, PairedMetricResult]> {
  return sortedMetricKeys(Object.keys(data.metrics))
    .map((key) => [key, data.metrics[key]] as [string, PairedMetricResult])
    .filter(([, item]) => item.n > 0);
}

function DifferencePlot({ metrics }: { metrics: Array<[string, PairedMetricResult]> }) {
  const plottable = metrics.filter(
    ([, item]) => item.difference !== null && item.n > 0,
  );
  if (plottable.length === 0) return null;
  const scale = Math.max(
    0.02,
    ...plottable.flatMap(([, item]) => [
      Math.abs(item.difference ?? 0),
      Math.abs(item.ci_low ?? 0),
      Math.abs(item.ci_high ?? 0),
    ]),
  );
  const toPercent = (value: number) => 50 + (value / scale) * 50;
  const clamp = (value: number) => Math.min(100, Math.max(0, value));
  return (
    <figure className="chart-frame">
      <figcaption>
        <div className="chart-title">Paired difference (right − left) with 95% bootstrap interval</div>
        <p className="chart-desc">
          Positive values favour the right side for higher-is-better metrics. The table above is the accessible,
          exact representation. No bars are shown when no metric has paired observations.
        </p>
      </figcaption>
      <div className="difference-chart" aria-hidden="true">
        {plottable.map(([key, item]) => {
          const diff = item.difference ?? 0;
          const low = item.ci_low ?? diff;
          const high = item.ci_high ?? diff;
          const zero = 50;
          const barLeft = clamp(Math.min(zero, toPercent(diff)));
          const barWidth = Math.max(1, Math.abs(toPercent(diff) - zero));
          const whiskerLeft = clamp(toPercent(low));
          const whiskerRight = clamp(toPercent(high));
          return (
            <div className="difference-row" key={key}>
              <span className="difference-label" title={humanizeKey(key)}>
                {humanizeKey(key)}
              </span>
              <div className="difference-track">
                <span className="difference-zero" />
                <span
                  className={`difference-bar ${diff < 0 ? "is-negative" : ""}`}
                  style={{ left: `${barLeft}%`, width: `${barWidth}%` }}
                />
                {item.ci_low !== null && item.ci_high !== null ? (
                  <span
                    className="difference-whisker"
                    style={{ left: `${whiskerLeft}%`, width: `${Math.max(0.5, whiskerRight - whiskerLeft)}%` }}
                  />
                ) : null}
              </div>
              <span className="difference-value">
                {formatSigned(diff)}
                <span className="metric-ci">
                  n={item.n}
                  {item.ci_low !== null && item.ci_high !== null
                    ? ` · [${formatSigned(item.ci_low)}, ${formatSigned(item.ci_high)}]`
                    : " · CI not estimated"}
                </span>
              </span>
            </div>
          );
        })}
        <div className="difference-axis">
          <span />
          <div className="difference-axis-track">
            <span>−{formatMetric(scale, 2)}</span>
            <span>0</span>
            <span>+{formatMetric(scale, 2)}</span>
          </div>
          <span />
        </div>
      </div>
    </figure>
  );
}

function buildPseudoReport(data: CompareResponse): ComparabilityReport {
  const failed = data.checks.filter((check) => !check.passed);
  return {
    status: data.status,
    rankings_allowed: data.rankings_allowed,
    cross_provider: true,
    summary: data.comparison_summary,
    checks: data.checks,
    blockers: failed.filter((check) => check.severity === "blocker"),
    warnings: failed.filter((check) => check.severity !== "blocker"),
    provider_ids: [data.left.provider_id, data.right.provider_id],
    k: data.left.k,
  };
}

function downloadJson(filename: string, payload: unknown) {
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 500);
}

export function ComparePage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [leftRunId, setLeftRunId] = useState("");
  const [leftProviderId, setLeftProviderId] = useState("");
  const [rightRunId, setRightRunId] = useState("");
  const [rightProviderId, setRightProviderId] = useState("");
  const [initialized, setInitialized] = useState(false);
  const [disagreementMetric, setDisagreementMetric] = useState("");
  const [disagreementSearch, setDisagreementSearch] = useState("");
  const [onlyDifferences, setOnlyDifferences] = useState(true);
  const [gateMetric, setGateMetric] = useState("");
  const [gateMaxDrop, setGateMaxDrop] = useState("0.02");
  const [gateError, setGateError] = useState("");
  const [appliedGate, setAppliedGate] = useState<{ metric: string; maxDrop: number } | null>(null);
  const [powerSimulation, setPowerSimulation] = useState(false);
  const [equivalenceMargin, setEquivalenceMargin] = useState("");
  const [appliedEquivalenceMargin, setAppliedEquivalenceMargin] = useState<number | null>(null);
  const [equivalenceError, setEquivalenceError] = useState("");
  const [clusterBootstrap, setClusterBootstrap] = useState(false);

  const runsQuery = useQuery({
    queryKey: ["runs"],
    queryFn: ({ signal }) => api.runs(signal),
    refetchInterval: (query) =>
      query.state.data?.runs.some((run) => ["running", "paused", "pending"].includes(run.status)) ? 2500 : 15000,
  });
  const runs = useMemo(
    () => (runsQuery.data?.runs ?? []).filter((run) => run.completed_items > 0),
    [runsQuery.data],
  );
  const leftRun = runs.find((run) => run.id === leftRunId) ?? null;
  const rightRun = runs.find((run) => run.id === rightRunId) ?? null;
  const leftProviderOptions = leftRun?.providers ?? [];
  const rightProviderOptions = rightRun?.providers ?? [];
  const selectionRevision = `${leftRun ? runProgressRevision(leftRun) : ""}|${rightRun ? runProgressRevision(rightRun) : ""}`;

  useEffect(() => {
    if (initialized || !runsQuery.data) return;
    const completeRuns = runsQuery.data.runs.filter((run) => run.completed_items > 0);
    if (completeRuns.length === 0) {
      setInitialized(true);
      return;
    }
    const param = (name: string) => searchParams.get(name) ?? "";
    const findRun = (id: string) => completeRuns.find((run) => run.id === id);
    const validProvider = (run: RunListItem | undefined, providerId: string) =>
      Boolean(run && providerId && run.providers.some((provider) => provider.id === providerId));
    const requestedLeftRun = findRun(param("leftRun"));
    const requestedRightRun = findRun(param("rightRun"));
    const requestedLeftProvider = param("leftProvider");
    const requestedRightProvider = param("rightProvider");
    let nextLeftRun: RunListItem | undefined;
    let nextLeftProvider = "";
    let nextRightRun: RunListItem | undefined;
    let nextRightProvider = "";
    if (validProvider(requestedLeftRun, requestedLeftProvider) && validProvider(requestedRightRun, requestedRightProvider)) {
      nextLeftRun = requestedLeftRun;
      nextLeftProvider = requestedLeftProvider;
      nextRightRun = requestedRightRun;
      nextRightProvider = requestedRightProvider;
    } else if (validProvider(requestedRightRun, requestedRightProvider)) {
      nextRightRun = requestedRightRun;
      nextRightProvider = requestedRightProvider;
      const baseline = completeRuns.find(
        (candidate) =>
          candidate.id !== requestedRightRun!.id &&
          candidate.dataset_id === requestedRightRun!.dataset_id &&
          candidate.dataset_version === requestedRightRun!.dataset_version &&
          candidate.k === requestedRightRun!.k &&
          candidate.created_at < requestedRightRun!.created_at &&
          candidate.providers.some((provider) => provider.id === requestedRightProvider),
      );
      if (baseline) {
        nextLeftRun = baseline;
        nextLeftProvider = requestedRightProvider;
      }
    } else {
      const latest = completeRuns[0];
      if (latest.providers.length >= 2) {
        nextLeftRun = latest;
        nextLeftProvider = latest.providers[0].id;
        nextRightRun = latest;
        nextRightProvider = latest.providers[1].id;
      } else {
        nextRightRun = latest;
        nextRightProvider = latest.providers[0]?.id ?? "";
        const baseline = completeRuns.find(
          (candidate) =>
            candidate.id !== latest.id &&
            candidate.dataset_id === latest.dataset_id &&
            candidate.dataset_version === latest.dataset_version &&
            candidate.k === latest.k &&
            candidate.created_at < latest.created_at &&
            candidate.providers.some((provider) => provider.id === nextRightProvider),
        );
        if (baseline) {
          nextLeftRun = baseline;
          nextLeftProvider = nextRightProvider;
        } else {
          nextLeftRun = latest;
          nextLeftProvider = nextRightProvider;
        }
      }
    }
    setLeftRunId(nextLeftRun?.id ?? "");
    setLeftProviderId(nextLeftProvider);
    setRightRunId(nextRightRun?.id ?? "");
    setRightProviderId(nextRightProvider);
    setInitialized(true);
    // Initialization is intentionally one-shot; selections after this point are user-controlled.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialized, runsQuery.data]);

  useEffect(() => {
    if (!initialized) return;
    const next = new URLSearchParams(searchParams);
    // The one-time bearer token is stripped from the address bar by the API
    // client. Never let React Router's cached initial location put it back.
    next.delete("token");
    const values: Record<string, string> = {
      leftRun: leftRunId,
      leftProvider: leftProviderId,
      rightRun: rightRunId,
      rightProvider: rightProviderId,
    };
    for (const [key, value] of Object.entries(values)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    if (next.toString() !== searchParams.toString()) setSearchParams(next, { replace: true });
  }, [initialized, leftProviderId, leftRunId, rightProviderId, rightRunId, searchParams, setSearchParams]);

  const ready = Boolean(leftRunId && leftProviderId && rightRunId && rightProviderId);
  const compareQuery = useQuery({
    // Refresh paired output as either selected run progresses; otherwise a
    // comparison opened mid-run would keep showing its first partial snapshot.
    queryKey: [
      "compare",
      leftRunId,
      leftProviderId,
      rightRunId,
      rightProviderId,
      selectionRevision,
      appliedGate?.metric ?? "",
      appliedGate?.maxDrop ?? null,
      powerSimulation,
      appliedEquivalenceMargin,
      clusterBootstrap,
    ],
    queryFn: ({ signal }) =>
      api.compare(
        {
          leftRun: leftRunId,
          leftProvider: leftProviderId,
          rightRun: rightRunId,
          rightProvider: rightProviderId,
          ...(appliedGate ? { gateMetric: appliedGate.metric, maxDrop: appliedGate.maxDrop } : {}),
          powerSimulation,
          ...(appliedEquivalenceMargin !== null
            ? { equivalenceMargin: appliedEquivalenceMargin }
            : {}),
          ...(clusterBootstrap ? { clusterBy: "category" as const } : {}),
        },
        signal,
      ),
    enabled: ready,
    retry: false,
  });
  const data = compareQuery.data;
  const metricEntries = useMemo(
    () => (data ? pairableMetricEntries(data) : []),
    [data],
  );
  const disagreementOptions = useMemo(() => {
    if (!data) return [];
    const keys = new Set<string>();
    for (const side of ["left", "right"] as const) {
      for (const perProvider of Object.values(data.query_metrics[side])) {
        for (const cell of Object.values(perProvider)) {
          for (const key of Object.keys(cell.metrics)) keys.add(key);
        }
      }
    }
    return sortedMetricKeys([...keys]);
  }, [data]);
  const activeDisagreementMetric =
    disagreementOptions.includes(disagreementMetric)
      ? disagreementMetric
      : disagreementOptions.find((key) => key.startsWith("ndcg@")) ??
        disagreementOptions[0] ??
        "";
  const gateMetricOptions = metricEntries.map(([key]) => key);
  const defaultGateMetric =
    gateMetricOptions.includes("ndcg@10")
      ? "ndcg@10"
      : gateMetricOptions.find((key) => key.startsWith("ndcg@")) ?? gateMetricOptions[0] ?? "";
  const activeGateMetric = gateMetricOptions.includes(gateMetric) ? gateMetric : defaultGateMetric;
  const gate = data?.regression_gate ?? null;

  const applyGate = () => {
    if (!activeGateMetric) {
      setGateError("No paired metric is available to evaluate a gate.");
      return;
    }
    const maxDrop = Number(gateMaxDrop);
    if (!Number.isFinite(maxDrop) || maxDrop < 0 || maxDrop > 1) {
      setGateError("Maximum allowed drop must be a number from 0 to 1.");
      return;
    }
    setGateError("");
    setAppliedGate({ metric: activeGateMetric, maxDrop });
  };

  const disagreementRows = useMemo(() => {
    if (!data || !activeDisagreementMetric) return [];
    const leftProvider = data.left.provider_id;
    const rightProvider = data.right.provider_id;
    const needle = disagreementSearch.trim().toLowerCase();
    const rows = Object.keys(data.query_meta)
      .map((queryId) => {
        const leftCell = data.query_metrics.left[queryId]?.[leftProvider];
        const rightCell = data.query_metrics.right[queryId]?.[rightProvider];
        const leftValue = leftCell?.metrics?.[activeDisagreementMetric] ?? null;
        const rightValue = rightCell?.metrics?.[activeDisagreementMetric] ?? null;
        const bothDefined = leftValue !== null && rightValue !== null;
        const diff = bothDefined ? rightValue - leftValue : null;
        return {
          queryId,
          meta: data.query_meta[queryId],
          leftCell,
          rightCell,
          leftValue,
          rightValue,
          diff,
        };
      })
      .filter((row) => {
        if (needle && !`${row.queryId} ${row.meta?.text ?? ""} ${row.meta?.category ?? ""}`.toLowerCase().includes(needle)) {
          return false;
        }
        if (!onlyDifferences) return true;
        const failed = row.leftCell?.status === "failed" || row.rightCell?.status === "failed";
        const undefinedMismatch = (row.leftValue === null) !== (row.rightValue === null);
        return failed || undefinedMismatch || (row.diff !== null && Math.abs(row.diff) > 1e-9);
      })
      .sort((a, b) => {
        const aFailed = Number(a.leftCell?.status === "failed" || a.rightCell?.status === "failed");
        const bFailed = Number(b.leftCell?.status === "failed" || b.rightCell?.status === "failed");
        if (aFailed !== bFailed) return bFailed - aFailed;
        return Math.abs(b.diff ?? 0) - Math.abs(a.diff ?? 0) || a.queryId.localeCompare(b.queryId);
      });
    return rows;
  }, [activeDisagreementMetric, data, disagreementSearch, onlyDifferences]);

  const header = (
    <PageHeader
      eyebrow="Paired analysis"
      title="Compare"
      subtitle="Compare two providers on the same frozen dataset, or compare the same provider across runs with paired bootstrap uncertainty."
      actions={
        <Button
          appearance="secondary"
          icon={<ArrowDownloadRegular />}
          disabled={!data}
          onClick={() => {
            if (data) {
              downloadJson(
                `compare-${data.left.run_id}-${data.left.provider_id}-vs-${data.right.run_id}-${data.right.provider_id}.json`,
                data,
              );
            }
          }}
        >
          Export comparison JSON
        </Button>
      }
    />
  );

  if (runsQuery.isLoading && !initialized) {
    return (
      <>
        {header}
        <LoadingBlock label="Loading eligible runs…" />
      </>
    );
  }
  if (runsQuery.isError && !runsQuery.data) {
    return (
      <>
        {header}
        <ErrorBlock message={formatApiError(runsQuery.error)} onRetry={() => void runsQuery.refetch()} />
      </>
    );
  }
  const runsRefreshNotice = runsQuery.isError && runsQuery.data ? (
    <InlineNotice intent="warning" title="Live runs refresh interrupted">
      Showing the last loaded eligible runs; a background refresh failed.{" "}
      <Button size="small" appearance="subtle" onClick={() => void runsQuery.refetch()}>
        Retry
      </Button>
    </InlineNotice>
  ) : null;
  if (runs.length === 0) {
    return (
      <>
        {header}
        {runsRefreshNotice}
        <div className="panel">
          <EmptyBlock
            title="No completed runs to compare yet"
            action={
              <Button appearance="primary" onClick={() => navigate("/benchmarks")}>
                Build a benchmark
              </Button>
            }
          >
            Comparisons need at least one completed provider call on each side. Run a benchmark, then return here.
          </EmptyBlock>
        </div>
      </>
    );
  }

  const selectRun = (side: "left" | "right", runId: string) => {
    const run = runs.find((candidate) => candidate.id === runId);
    const currentProvider = side === "left" ? leftProviderId : rightProviderId;
    const provider =
      run?.providers.find((candidate) => candidate.id === currentProvider) ?? run?.providers[0];
    if (side === "left") {
      setLeftRunId(runId);
      setLeftProviderId(provider?.id ?? "");
    } else {
      setRightRunId(runId);
      setRightProviderId(provider?.id ?? "");
    }
  };

  const swapSides = () => {
    setLeftRunId(rightRunId);
    setLeftProviderId(rightProviderId);
    setRightRunId(leftRunId);
    setRightProviderId(leftProviderId);
  };

  const selectionPanel = (
    <section className="panel" aria-label="Comparison selection">
      <div className="compare-controls" style={{ gridTemplateColumns: "minmax(0, 1fr) 36px minmax(0, 1fr)" }}>
        <div className="compare-side">
          <div className="compare-side-label">Left · baseline</div>
          <div className="form-field">
            <label htmlFor="compare-left-run">Run</label>
            <select
              id="compare-left-run"
              className="native-select"
              value={leftRunId}
              onChange={(event) => selectRun("left", event.target.value)}
            >
              {!leftRun ? <option value="">Select a completed run</option> : null}
              {runs.map((run) => (
                <option key={run.id} value={run.id}>
                  {run.name} · {formatDateTime(run.created_at)}
                </option>
              ))}
            </select>
          </div>
          <div className="form-field">
            <label htmlFor="compare-left-provider">Provider</label>
            <select
              id="compare-left-provider"
              className="native-select"
              value={leftProviderId}
              onChange={(event) => setLeftProviderId(event.target.value)}
            >
              {leftProviderOptions.map((provider) => (
                <option key={provider.id} value={provider.id}>
                  {provider.name} ({provider.id})
                </option>
              ))}
            </select>
          </div>
        </div>
        <Button
          appearance="subtle"
          icon={<ArrowSwapRegular />}
          aria-label="Swap left and right sides"
          title="Swap left and right"
          onClick={swapSides}
          style={{ alignSelf: "center" }}
        />
        <div className="compare-side">
          <div className="compare-side-label">Right · candidate</div>
          <div className="form-field">
            <label htmlFor="compare-right-run">Run</label>
            <select
              id="compare-right-run"
              className="native-select"
              value={rightRunId}
              onChange={(event) => selectRun("right", event.target.value)}
            >
              {!rightRun ? <option value="">Select a completed run</option> : null}
              {runs.map((run) => (
                <option key={run.id} value={run.id}>
                  {run.name} · {formatDateTime(run.created_at)}
                </option>
              ))}
            </select>
          </div>
          <div className="form-field">
            <label htmlFor="compare-right-provider">Provider</label>
            <select
              id="compare-right-provider"
              className="native-select"
              value={rightProviderId}
              onChange={(event) => setRightProviderId(event.target.value)}
            >
              {rightProviderOptions.map((provider) => (
                <option key={provider.id} value={provider.id}>
                  {provider.name} ({provider.id})
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>
      <p className="small muted" style={{ margin: "10px 0 0" }}>
        Paired comparisons use intent-to-treat failure penalties for the same attempted query set; completed metrics
        that are structurally undefined stay missing. The table reports valid n for each metric. Different dataset
        snapshots are refused, not silently aligned.
      </p>
    </section>
  );

  return (
    <>
      {header}
      <div className="stack">
        {runsRefreshNotice}
        {compareQuery.isError && compareQuery.data ? (
          <InlineNotice intent="warning" title="Live comparison refresh interrupted">
            Showing the last loaded comparison; a background refresh failed.{" "}
            <Button size="small" appearance="subtle" onClick={() => void compareQuery.refetch()}>
              Retry
            </Button>
          </InlineNotice>
        ) : null}
        {selectionPanel}
        {!ready ? (
          <div className="panel">
            <EmptyBlock title="Select both sides">
              Choose a baseline and candidate run/provider. Eligible runs must contain at least one completed provider
              call.
            </EmptyBlock>
          </div>
        ) : compareQuery.isLoading && !compareQuery.data ? (
          <div className="panel">
            <LoadingBlock label="Computing paired differences and bootstrap intervals…" />
          </div>
        ) : compareQuery.isError && !compareQuery.data ? (
          <div className="panel">
            <ErrorBlock
              message={formatApiError(compareQuery.error)}
              onRetry={() => void compareQuery.refetch()}
            />
            <p className="small muted" style={{ marginTop: 10, marginBottom: 0 }}>
              A comparison is refused when the two runs use different dataset snapshots. Both sides also need at least
              one completed query for the selected provider.
            </p>
          </div>
        ) : data ? (
          <>
            <section className="panel" aria-labelledby="comparison-summary-heading">
              <div className="row" style={{ justifyContent: "space-between", alignItems: "flex-start" }}>
                <div style={{ minWidth: 0 }}>
                  <div className="page-eyebrow">Paired comparison · right minus left</div>
                  <h2 className="compare-pair-title" id="comparison-summary-heading">
                    {data.left.provider_name} <span className="muted">→</span> {data.right.provider_name}
                    <ToneBadge
                      tone={
                        data.status === "comparable"
                          ? "success"
                          : data.status === "limited"
                            ? "warning"
                            : "danger"
                      }
                    >
                      {data.status === "not_comparable"
                        ? "Not comparable"
                        : data.status === "limited"
                          ? "Limited comparability"
                          : "Comparable"}
                    </ToneBadge>
                    <ToneBadge tone={data.rankings_allowed ? "success" : "warning"}>
                      {data.rankings_allowed ? "Rankings allowed within limitations" : "Rankings withheld"}
                    </ToneBadge>
                  </h2>
                  <p className="compare-pair-sub">
                    Left <code>{data.left.run_id}</code> · {data.left.execution_mode} · k={data.left.k} ·{" "}
                    {data.left.summary.queries_completed} completed calls
                    <br />
                    Right <code>{data.right.run_id}</code> · {data.right.execution_mode} · k={data.right.k} ·{" "}
                    {data.right.summary.queries_completed} completed calls
                  </p>
                  <div className="row" style={{ marginTop: 8 }}>
                    <ToneBadge tone={data.dataset.synthetic ? "warning" : "neutral"}>
                      {data.dataset.synthetic ? "Synthetic dataset · not enterprise evidence" : "User-supplied dataset · provenance not independently verified"}
                    </ToneBadge>
                    <span className="small muted">
                      {data.dataset.id}@{data.dataset.version} · {data.samples} bootstrap resamples
                    </span>
                  </div>
                </div>
                <div className="row" style={{ justifyContent: "flex-end" }}>
                  <Link to={`/runs/${data.left.run_id}`} className="small">
                    Open left run
                  </Link>
                  <span aria-hidden className="muted">
                    ·
                  </span>
                  <Link to={`/runs/${data.right.run_id}`} className="small">
                    Open right run
                  </Link>
                </div>
              </div>
            </section>

            {data.dataset.synthetic ? (
              <InlineNotice intent="warning" title="Synthetic benchmark evidence">
                This comparison validates metric, pairing, and uncertainty machinery. It is not evidence of real
                Microsoft 365, Copilot, Work IQ, Graph Search, or vendor performance.
              </InlineNotice>
            ) : null}
            <ComparabilityPanel report={buildPseudoReport(data)} />

            <section className="panel" aria-labelledby="regression-gate-heading">
              <SectionHeader
                title="Regression gate"
                note="Optional engine-side decision for one paired metric; computed on demand"
              />
              <span className="sr-only" id="regression-gate-heading">
                Regression gate
              </span>
              <p className="small muted" style={{ marginTop: 0 }}>
                Test whether the candidate (right) is worse than the baseline (left) by at least the chosen tolerance,
                in the metric&rsquo;s better direction. The gate evaluates only when rankings are allowed and paired
                evidence is sufficient. &ldquo;Not evaluated&rdquo; or &ldquo;insufficient evidence&rdquo; is not a pass.
              </p>
              {metricEntries.length === 0 ? (
                <p className="small muted" style={{ marginBottom: 0 }}>
                  No paired metric is available to evaluate a gate.
                </p>
              ) : (
                <form
                  className="row"
                  style={{ alignItems: "flex-end", flexWrap: "wrap", gap: 12 }}
                  noValidate
                  onSubmit={(event) => {
                    event.preventDefault();
                    applyGate();
                  }}
                >
                  <div className="form-field" style={{ minWidth: 240 }}>
                    <label htmlFor="compare-gate-metric">Gate metric</label>
                    <select
                      id="compare-gate-metric"
                      className="native-select"
                      value={activeGateMetric}
                      onChange={(event) => setGateMetric(event.target.value)}
                    >
                      {gateMetricOptions.map((key) => (
                        <option key={key} value={key}>
                          {humanizeKey(key)}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="form-field" style={{ width: 210 }}>
                    <label htmlFor="compare-gate-max-drop">Maximum allowed drop (0–1)</label>
                    <Input
                      id="compare-gate-max-drop"
                      type="number"
                      min={0}
                      max={1}
                      step={0.005}
                      value={gateMaxDrop}
                      onChange={(_, input) => setGateMaxDrop(input.value)}
                      aria-invalid={Boolean(gateError)}
                      aria-describedby="compare-gate-hint"
                    />
                  </div>
                  <Button type="submit" appearance="secondary">
                    Evaluate gate
                  </Button>
                  <span className="sr-only" id="compare-gate-hint">
                    Tolerance in the metric&rsquo;s 0 to 1 units.
                  </span>
                </form>
              )}
              {gateError ? (
                <p className="small tone-danger" role="alert" style={{ marginBottom: 0 }}>
                  {gateError}
                </p>
              ) : null}
              {gate ? (
                <div
                  style={{
                    marginTop: 14,
                    paddingTop: 14,
                    borderTop: "1px solid var(--colorNeutralStroke2)",
                  }}
                >
                  <div className="row" style={{ alignItems: "center", flexWrap: "wrap", gap: 8 }}>
                    <ToneBadge tone={GATE_DECISION_TONE[gate.decision]}>
                      {GATE_DECISION_LABEL[gate.decision]}
                    </ToneBadge>
                    <span className="small">
                      {humanizeKey(gate.metric)} · tolerance {formatMetric(gate.max_drop)} ·{" "}
                      {gate.direction === "higher_is_better"
                        ? "higher is better"
                        : gate.direction === "lower_is_better"
                          ? "lower is better"
                          : "direction unavailable"}
                      {typeof gate.n === "number" ? ` · paired n=${gate.n}` : ""}
                    </span>
                  </div>
                  {typeof gate.difference === "number" &&
                  typeof gate.ci_low === "number" &&
                  typeof gate.ci_high === "number" ? (
                    <p className="small" style={{ margin: "8px 0 0" }}>
                      Paired difference (right − left): <strong>{formatSigned(gate.difference)}</strong> · 95% CI{" "}
                      [{formatMetric(gate.ci_low)}, {formatMetric(gate.ci_high)}]
                    </p>
                  ) : null}
                  {gate.reason ? (
                    <p className="small" style={{ margin: "6px 0 0" }}>
                      {gate.reason}
                    </p>
                  ) : null}
                  {gate.rule ? (
                    <p className="small muted" style={{ margin: "6px 0 0" }}>
                      Rule: {gate.rule}
                    </p>
                  ) : null}
                  {gate.caveat ? (
                    <p className="small muted" style={{ margin: "6px 0 0" }}>
                      {gate.caveat}
                    </p>
                  ) : null}
                  {typeof gate.non_inferiority_tolerance === "number" ? (
                    <p className="small muted" style={{ margin: "6px 0 0" }}>
                      Non-inferiority tolerance: {formatMetric(gate.non_inferiority_tolerance)} · worse-side CI bound{" "}
                      {formatMetric(gate.worse_side_ci_bound ?? null)} ·{" "}
                      {gate.non_inferior ? "within tolerance" : "not within tolerance"}
                    </p>
                  ) : null}
                  <p className="small muted" style={{ margin: "6px 0 0" }}>
                    Comparability status: {gate.comparison_status ?? "unknown"} · rankings{" "}
                    {gate.rankings_allowed ? "allowed" : "withheld"}
                  </p>
                </div>
              ) : (
                <p className="small muted" style={{ margin: "10px 0 0" }}>
                  No gate has been evaluated for this comparison yet. The decision is computed by the engine, not
                  recomputed in the browser.
                </p>
              )}
            </section>

            <section className="panel" aria-labelledby="difference-table-heading">
              <SectionHeader
                title="Metric differences"
                note="Intent-to-treat paired means: failed calls are penalized as worst bounded scores; CI is a seeded paired percentile bootstrap interval"
              />
              <span className="sr-only" id="difference-table-heading">
                Metric differences
              </span>
              {metricEntries.length === 0 ? (
                <EmptyBlock title="No paired metric differences can be computed">
                  {data.same_k
                    ? "No metric is present on both sides with paired observations. Review failed calls and the comparability checks."
                    : `The two sides use different top-K values (left k=${data.left.k}, right k=${data.right.k}). Choose runs with the same K.`}
                </EmptyBlock>
              ) : (
                <>
                  <div className="table-wrap">
                    <table className="data-table">
                      <caption className="sr-only">Paired metric differences with bootstrap confidence intervals</caption>
                      <thead>
                        <tr>
                          <th scope="col">Metric</th>
                          <th scope="col" className="num">Left mean</th>
                          <th scope="col" className="num">Right mean</th>
                          <th scope="col" className="num">Δ right − left</th>
                          <th scope="col" className="num">95% bootstrap CI</th>
                          <th scope="col" className="num">p (Holm)</th>
                          <th scope="col" className="num">Cohen d_z</th>
                          <th scope="col" className="num">Paired n</th>
                        </tr>
                      </thead>
                      <tbody>
                        {metricEntries.map(([key, item]) => (
                          <tr key={key}>
                            <th scope="row" title={item.definition || undefined}>
                              {humanizeKey(key)}
                            </th>
                            <td className="num">{formatMetric(item.left_mean)}</td>
                            <td className="num">{formatMetric(item.right_mean)}</td>
                            <td className="num">
                              <span className={deltaTone(key, item.difference, data.rankings_allowed)}>
                                {formatSigned(item.difference)}
                              </span>
                            </td>
                            <td className="num">
                              {item.ci_low === null || item.ci_high === null
                                ? "not estimated"
                                : `[${formatMetric(item.ci_low)}, ${formatMetric(item.ci_high)}]`}
                            </td>
                            <td className="num" title={item.p_value_method ?? undefined}>
                              {item.p_value_holm === null || item.p_value_holm === undefined
                                ? "—"
                                : item.p_value_holm < 0.001
                                  ? "<0.001"
                                  : formatMetric(item.p_value_holm)}
                            </td>
                            <td className="num">
                              {item.effect_size_cohens_dz === null || item.effect_size_cohens_dz === undefined
                                ? "—"
                                : `${item.effect_size_cohens_dz >= 0 ? "+" : ""}${item.effect_size_cohens_dz.toFixed(2)}`}
                            </td>
                            <td className="num">{item.n}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <details style={{ marginTop: 12 }}>
                    <summary className="small">Reading effect sizes and uncertainty</summary>
                    <p className="small muted" style={{ margin: "8px 0" }}>
                      Cohen d_z is the mean paired difference divided by its sample SD: a unitless descriptive shift on
                      this benchmark's paired queries, signed right minus left. There are no universal small/medium/large
                      thresholds, and values are not directly comparable across metrics or datasets.
                    </p>
                    <p className="small muted" style={{ margin: "8px 0" }}>
                      The p column is the Holm-adjusted paired sign-flip value: evidence against symmetric zero shift under
                      exchangeability, not the probability the null is true or the chance a rerun repeats. Read it with the
                      effect, confidence interval and paired n. The 95% CI and difference plot show uncertainty of this
                      sample's paired mean difference, not external validity, provider drift or live equivalence.
                    </p>
                  </details>
                  <details style={{ marginTop: 12 }}>
                    <summary className="small">Equivalence testing (TOST)</summary>
                    <p className="small muted" style={{ margin: "8px 0" }}>
                      Pre-register a margin in the metric&rsquo;s original units. The optional two one-sided test
                      reports whether this sample&rsquo;s paired mean-difference confidence interval lies fully inside
                      &plusmn;margin; it is not proof of practical equivalence or future stability.
                    </p>
                    <form
                      className="row"
                      style={{ alignItems: "flex-end", flexWrap: "wrap", gap: 12 }}
                      noValidate
                      onSubmit={(event) => {
                        event.preventDefault();
                        const trimmed = equivalenceMargin.trim();
                        if (!trimmed) {
                          setEquivalenceError("Enter a positive equivalence margin.");
                          return;
                        }
                        const parsed = Number(trimmed);
                        if (!Number.isFinite(parsed) || parsed <= 0) {
                          setEquivalenceError("Enter a positive finite margin in metric units.");
                          return;
                        }
                        setEquivalenceError("");
                        setAppliedEquivalenceMargin(parsed);
                      }}
                    >
                      <div className="form-field" style={{ width: 260 }}>
                        <label htmlFor="compare-equivalence-margin">Equivalence margin (± metric units)</label>
                        <Input
                          id="compare-equivalence-margin"
                          type="number"
                          min={0}
                          step={0.005}
                          value={equivalenceMargin}
                          onChange={(_, input) => setEquivalenceMargin(input.value)}
                          aria-invalid={Boolean(equivalenceError)}
                          aria-describedby="compare-equivalence-hint"
                        />
                        <span className="sr-only" id="compare-equivalence-hint">
                          A positive finite pre-registered margin in the metric&rsquo;s original units.
                        </span>
                      </div>
                      <Button type="submit" appearance="secondary">
                        Apply equivalence margin
                      </Button>
                      {appliedEquivalenceMargin !== null ? (
                        <Button
                          appearance="subtle"
                          onClick={() => {
                            setAppliedEquivalenceMargin(null);
                            setEquivalenceMargin("");
                            setEquivalenceError("");
                          }}
                        >
                          Clear
                        </Button>
                      ) : null}
                    </form>
                    {equivalenceError ? (
                      <p className="small tone-danger" role="alert" style={{ marginBottom: 0 }}>
                        {equivalenceError}
                      </p>
                    ) : null}
                    {appliedEquivalenceMargin !== null ? (
                      <div style={{ marginTop: 10 }}>
                        <p className="small muted" style={{ marginTop: 0 }}>
                          Paired TOST at pre-registered margin &plusmn;{formatMetric(appliedEquivalenceMargin)}: an
                          &ldquo;equivalent&rdquo; verdict applies only to this sample mean, not external validity.
                        </p>
                        <ul className="small" style={{ margin: 0, paddingLeft: 20 }}>
                          {metricEntries.map(([key, item]) => {
                            const equivalence = item.equivalence;
                            if (!equivalence) {
                              return <li key={key}>{humanizeKey(key)}: no equivalence summary returned.</li>;
                            }
                            if (!equivalence.available) {
                              return (
                                <li key={key}>
                                  {humanizeKey(key)}: unavailable
                                  {equivalence.reason ? ` — ${equivalence.reason}` : "."}
                                </li>
                              );
                            }
                            return (
                              <li key={key}>
                                {humanizeKey(key)}:{" "}
                                <strong>{equivalence.equivalent ? "equivalent" : "not equivalent"}</strong>; TOST p={" "}
                                {equivalence.p_value == null ? "not estimated" : formatMetric(equivalence.p_value)}; CI{" "}
                                [{formatMetric(equivalence.ci_low ?? null)}, {formatMetric(equivalence.ci_high ?? null)}];
                                n={equivalence.n ?? item.n}.
                              </li>
                            );
                          })}
                        </ul>
                      </div>
                    ) : null}
                  </details>
                  <details style={{ marginTop: 12 }}>
                    <summary className="small">Category-clustered bootstrap</summary>
                    <p className="small muted" style={{ margin: "8px 0" }}>
                      Optional uncertainty check: resamples whole query categories with replacement and retains every
                      paired query in a sampled category. It reflects within-category dependence; it is descriptive, not
                      a significance test and does not fix an unjustified cluster label.
                    </p>
                    <Switch
                      checked={clusterBootstrap}
                      onChange={(_, input) => setClusterBootstrap(input.checked)}
                      label="Cluster bootstrap by query category"
                    />
                    {clusterBootstrap ? (
                      <div style={{ marginTop: 10 }}>
                        <ul className="small" style={{ margin: 0, paddingLeft: 20 }}>
                          {metricEntries.map(([key, item]) => {
                            const clustered = item.cluster_bootstrap;
                            if (!clustered) {
                              return <li key={key}>{humanizeKey(key)}: no cluster summary returned.</li>;
                            }
                            if (!clustered.available) {
                              return (
                                <li key={key}>
                                  {humanizeKey(key)}: unavailable
                                  {clustered.small_sample_warning ? ` — ${clustered.small_sample_warning}` : "."}
                                </li>
                              );
                            }
                            return (
                              <li key={key}>
                                {humanizeKey(key)}: {clustered.clusters} clusters; cluster CI [
                                {formatMetric(clustered.ci_low ?? null)}, {formatMetric(clustered.ci_high ?? null)}]; n=
                                {clustered.n}; max cluster n={clustered.max_cluster_size}; singleton clusters=
                                {clustered.singleton_clusters}.
                              </li>
                            );
                          })}
                        </ul>
                      </div>
                    ) : null}
                  </details>
                  <details style={{ marginTop: 12 }}>
                    <summary className="small">Power &amp; MDE planning</summary>
                    <p className="small muted" style={{ margin: "8px 0" }}>
                      Normal-approximation planning aid over observed paired differences — not a significance test.
                      It ignores multiplicity, clustering and non-normality. Gate decisions do not use it.
                    </p>
                    <Switch
                      checked={powerSimulation}
                      onChange={(_, input) => setPowerSimulation(input.checked)}
                      label="Include simulation-based power check"
                    />
                    <p className="small muted" style={{ margin: "4px 0 8px" }}>
                      Opt in to a deterministic Monte Carlo check (normal sample-mean model) using the observed
                      paired SD. It is a planning aid, not a significance test or guarantee; it ignores clustering
                      and non-normality. Changing this switch re-requests the comparison.
                    </p>
                    <ul className="small" style={{ margin: 0, paddingLeft: 20 }}>
                      {metricEntries.map(([key, item]) => {
                        const guidance = item.power_guidance;
                        if (!guidance?.available) {
                          return (
                            <li key={key}>
                              {humanizeKey(key)}: unavailable
                              {guidance?.reason ? ` — ${guidance.reason}` : " for this metric."}
                            </li>
                          );
                        }
                        return (
                          <li key={key}>
                            {humanizeKey(key)}: MDE at n={item.n} is{" "}
                            {formatMetric(guidance.mde_at_observed_n ?? null)}
                            {guidance.required_pairs_for_observed_effect == null
                              ? "; no finite pair count for a zero observed mean."
                              : `; about ${guidance.required_pairs_for_observed_effect} paired queries for the observed effect at ${Math.round((guidance.target_power ?? 0.8) * 100)}% power.`}{" "}
                            {guidance.achievable_power_at_observed_n == null
                              ? null
                              : `Implied power at n: ${Math.round(guidance.achievable_power_at_observed_n * 100)}%.`}
                          </li>
                        );
                      })}
                    </ul>
                    {powerSimulation ? (
                      <div style={{ marginTop: 12 }}>
                        <p className="small muted" style={{ margin: "0 0 6px" }}>
                          Simulation-based power check — 1,000 seeded normal-model draws per effect. This is
                          planning metadata only and does not alter differences, p-values or gate decisions.
                        </p>
                        <ul className="small" style={{ margin: 0, paddingLeft: 20 }}>
                          {metricEntries.map(([key, item]) => {
                            const simulation = item.power_simulation;
                            if (!simulation) {
                              return <li key={key}>{humanizeKey(key)}: no simulation summary returned.</li>;
                            }
                            if (!simulation.available) {
                              return (
                                <li key={key}>
                                  {humanizeKey(key)}: simulation unavailable
                                  {simulation.reason ? ` — ${simulation.reason}` : " for this metric."}
                                </li>
                              );
                            }
                            return (
                              <li key={key}>
                                {humanizeKey(key)}:{" "}
                                {(simulation.effect_rows ?? []).map((row) => (
                                  <span key={`${key}-${row.effect}`}>
                                    effect {formatMetric(row.effect)} → power{" "}
                                    {Math.round(row.power_estimate * 100)}% (MC 95% CI{" "}
                                    {Math.round(row.power_ci_low * 100)}–{Math.round(row.power_ci_high * 100)}%;{" "}
                                    analytic {Math.round(row.analytic_power * 100)}%;
                                    {row.within_tolerance ? " within" : " outside"} tolerance).{" "}
                                  </span>
                                ))}
                              </li>
                            );
                          })}
                        </ul>
                      </div>
                    ) : null}
                  </details>
                  <div style={{ marginTop: 16 }}>
                    <DifferencePlot metrics={metricEntries} />
                  </div>
                  <details style={{ marginTop: 12 }}>
                    <summary className="small">Metric definitions</summary>
                    <dl
                      style={{
                        display: "grid",
                        gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 300px), 1fr))",
                        gap: "10px 22px",
                        margin: "10px 0 0",
                      }}
                    >
                      {metricEntries.map(([key, item]) => (
                        <div key={key}>
                          <dt style={{ fontSize: 12.5, fontWeight: 650, marginBottom: 2 }}>{humanizeKey(key)}</dt>
                          <dd className="small muted" style={{ margin: 0 }}>
                            {item.definition || "Definition not provided by the engine."}
                          </dd>
                        </div>
                      ))}
                    </dl>
                  </details>
                  <p className="small muted" style={{ marginTop: 12, marginBottom: 0 }}>
                    Δ is right minus left. For a higher-is-better metric, a positive Δ favours the right side; for
                    duplicate and missing-source rates, a negative Δ favours the right side. Green/red tone is shown
                    only when rankings are allowed; otherwise values are neutral diagnostics. Intervals cover
                    query-sampling variability only and are not adjusted for multiple comparisons. Holm-adjusted two-sided
                    paired sign-flip p-values are descriptive and do not establish practical significance. A failed call scores
                    0 for higher-is-better metrics and 1 for lower-is-better rates; completed-but-structurally-undefined
                    observations stay excluded. “n” counts paired observations after that eligibility rule.
                    {metricEntries.some(([, item]) => item.small_sample_warning) ? (
                      <> {metricEntries.find(([, item]) => item.small_sample_warning)?.[1].small_sample_warning}</>
                    ) : null}
                  </p>
                </>
              )}
            </section>

            <section className="panel" aria-labelledby="disagreements-heading">
              <SectionHeader
                title="Query-level disagreements"
                note="Paired query observations across both runs; zero differences include agreement within rounding"
              />
              <span className="sr-only" id="disagreements-heading">
                Query-level disagreements
              </span>
              <div className="table-toolbar">
                <div className="table-toolbar-group">
                  <Input
                    value={disagreementSearch}
                    onChange={(_, input) => setDisagreementSearch(input.value)}
                    placeholder="Search query id, text, category…"
                    aria-label="Search query disagreements"
                    contentBefore={<SearchRegular />}
                  />
                  <select
                    className="native-select"
                    aria-label="Metric for query-level disagreements"
                    value={activeDisagreementMetric}
                    onChange={(event) => setDisagreementMetric(event.target.value)}
                  >
                    {disagreementOptions.map((key) => (
                      <option key={key} value={key}>
                        {humanizeKey(key)}
                      </option>
                    ))}
                  </select>
                  <label className="small row" style={{ gap: 6 }}>
                    <Switch
                      checked={onlyDifferences}
                      onChange={(_, input) => setOnlyDifferences(input.checked)}
                      aria-label="Show only queries with a difference or failed call"
                    />
                    Only differences / failures
                  </label>
                </div>
                <span className="table-count">
                  Showing {disagreementRows.length} of {Object.keys(data.query_meta).length} queries
                </span>
              </div>
              {disagreementRows.length === 0 ? (
                <EmptyBlock title="No query rows match these filters">
                  {onlyDifferences
                    ? "Every query with data agreed on this metric, or no query had a failed call. Turn off “Only differences / failures” to inspect all rows."
                    : "Try another metric or clear the search text."}
                </EmptyBlock>
              ) : (
                <div className="table-wrap">
                  <table className="data-table">
                    <caption className="sr-only">Query-level paired observations for the selected metric</caption>
                    <thead>
                      <tr>
                        <th scope="col">Query</th>
                        <th scope="col" className="num">Left {humanizeKey(activeDisagreementMetric)}</th>
                        <th scope="col" className="num">Right {humanizeKey(activeDisagreementMetric)}</th>
                        <th scope="col" className="num">Δ right − left</th>
                        <th scope="col">Observation</th>
                        <th scope="col">Inspect</th>
                      </tr>
                    </thead>
                    <tbody>
                      {disagreementRows.map((row) => {
                        const leftFailed = row.leftCell?.status === "failed";
                        const rightFailed = row.rightCell?.status === "failed";
                        return (
                          <tr key={row.queryId}>
                            <td>
                              <span className="query-table-text">{row.meta?.text ?? row.queryId}</span>
                              <span className="query-id">{row.queryId}</span>
                              <span className="metric-ci">
                                {humanizeCategory(row.meta?.category ?? "uncategorized")} · {row.meta?.language ?? ""}
                              </span>
                            </td>
                            <td className="num">
                              <span className={leftFailed ? "tone-danger" : undefined}>
                                {failureLabel(row.leftValue, row.leftCell?.status)}
                              </span>
                            </td>
                            <td className="num">
                              <span className={rightFailed ? "tone-danger" : undefined}>
                                {failureLabel(row.rightValue, row.rightCell?.status)}
                              </span>
                            </td>
                            <td className="num">
                              {row.diff === null ? (
                                <span className="muted">—</span>
                              ) : (
                                <span className={deltaTone(activeDisagreementMetric, row.diff, data.rankings_allowed)}>
                                  {formatSigned(row.diff)}
                                </span>
                              )}
                            </td>
                            <td>
                              {leftFailed || rightFailed ? (
                                <span className="small tone-danger">
                                  {leftFailed ? "left failed" : ""}
                                  {leftFailed && rightFailed ? " · " : ""}
                                  {rightFailed ? "right failed" : ""}
                                </span>
                              ) : row.leftValue === null || row.rightValue === null ? (
                                <span className="small tone-warning">undefined on {(row.leftValue === null || row.leftCell?.status !== "completed") && (row.rightValue === null || row.rightCell?.status !== "completed") ? "both sides" : "one side"}</span>
                              ) : Math.abs(row.diff ?? 0) < 1e-9 ? (
                                <span className="small muted">agreement</span>
                              ) : (
                                <span className="small">
                                  {!data.rankings_allowed
                                    ? `${(row.diff ?? 0) > 0 ? "right" : "left"} scored higher on this metric; rankings withheld`
                                    : (row.diff ?? 0) > 0
                                      ? lowerIsBetter(activeDisagreementMetric)
                                        ? "right is worse"
                                        : "right is better"
                                      : lowerIsBetter(activeDisagreementMetric)
                                        ? "left is worse"
                                        : "left is better"}
                                </span>
                              )}
                            </td>
                            <td>
                              <div className="stack stack-sm" style={{ gap: 3 }}>
                                <Link
                                  to={`/runs/${data.left.run_id}?query=${encodeURIComponent(row.queryId)}`}
                                  className="small"
                                >
                                  Left
                                </Link>
                                <Link
                                  to={`/runs/${data.right.run_id}?query=${encodeURIComponent(row.queryId)}`}
                                  className="small"
                                >
                                  Right
                                </Link>
                              </div>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
              <p className="small muted" style={{ marginTop: 10, marginBottom: 0 }}>
                Undefined values mean the query had no relevant judgment for recall-type metrics or at least one side
                failed; they are not imputed as zero. Open a run’s Query Inspector to see exact judgments, returned
                order, raw provider payloads, and execution timing.
              </p>
            </section>
          </>
        ) : null}
      </div>
    </>
  );
}
