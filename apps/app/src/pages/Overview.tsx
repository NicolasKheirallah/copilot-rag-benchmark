import { Button, Tab, TabList } from "@fluentui/react-components";
import {
  ArrowClockwiseRegular,
  ArrowRightRegular,
  ArrowSwapRegular,
  PlayCircleRegular,
  PlugConnectedRegular,
  WarningRegular,
} from "@fluentui/react-icons";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, formatApiError } from "../api/client";
import {
  PerformanceTrendChart,
  MetricTrendChart,
  ProviderLatencyChart,
  type TrendPoint,
} from "../components/charts";
import {
  EmptyBlock,
  ErrorBlock,
  InlineNotice,
  LoadingBlock,
  PageHeader,
  SectionHeader,
  ToneBadge,
} from "../components/ui";
import { SeedDemoAction } from "../components/SeedDemoAction";
import {
  executionModeLabel,
  formatDateShort,
  formatDateTime,
  formatDuration,
  formatMetric,
  formatMs,
  formatPercent,
  humanizeToken,
  isActiveStatus,
  metricValue,
  providerColor,
  runStatusLabel,
  runStatusTone,
} from "../lib/format";
import type { Overview, TrendQualityPoint } from "../api/types";

type QualityMetric = "ndcg" | "recall" | "mrr" | "precision";

const QUALITY_LABELS: Record<QualityMetric, string> = {
  ndcg: "nDCG",
  recall: "Recall",
  mrr: "MRR",
  precision: "Precision",
};

function toTrendPoints(points: TrendQualityPoint[], metric: QualityMetric): TrendPoint[] {
  return points.map((point) => ({
    run_id: point.run_id,
    run_name: point.run_name,
    created_at: point.created_at,
    provider_id: point.provider_id,
    provider_key: point.provider_key,
    execution_mode: point.execution_mode,
    k: point.k,
    dataset_id: point.dataset_id,
    dataset_version: point.dataset_version,
    dataset_sha256: point.dataset_sha256,
    synthetic: point.synthetic,
    queries_completed: point.queries_completed,
    queries_attempted: point.queries_attempted,
    queries_failed: point.queries_failed,
    provider_name: point.provider_name,
    value: point[metric],
  }));
}

function LatestRunPanel({ overview }: { overview: Overview }) {
  const navigate = useNavigate();
  const run = overview.latest_run;
  if (!run) {
    return (
      <section className="panel latest-run-panel" aria-labelledby="latest-run-heading">
        <SectionHeader title="Latest benchmark" />
        <EmptyBlock
          icon={<PlayCircleRegular />}
          title="No completed benchmark yet"
          action={
            <Button appearance="primary" icon={<PlayCircleRegular />} onClick={() => navigate("/benchmarks")}>
              Build a benchmark
            </Button>
          }
        >
          Start with the synthetic enterprise suite and a pair of local baselines. Every call is checkpointed
          locally, and provider rankings are withheld automatically when the comparison is not justified.
        </EmptyBlock>
      </section>
    );
  }
  const providers = overview.latest_providers;
  const selectedQueryCount = run.selected_query_count ?? 0;
  const isQuerySubset =
    selectedQueryCount > 0 && run.dataset_query_count != null && selectedQueryCount < run.dataset_query_count;
  return (
    <section className="panel latest-run-panel" aria-labelledby="latest-run-heading">
      <SectionHeader
        title="Latest benchmark"
        actions={
          <Button
            appearance="subtle"
            size="small"
            icon={<ArrowRightRegular />}
            iconPosition="after"
            onClick={() => navigate(`/runs/${run.id}`)}
          >
            Open results
          </Button>
        }
      />
      <div className="latest-run-head">
        <div>
          <h3 className="latest-run-title" id="latest-run-heading">
            <Link className="recent-run-link" to={`/runs/${run.id}`}>
              {run.name}
            </Link>
          </h3>
          <div className="run-meta">
            <span>{formatDateTime(run.created_at)}</span>
            <span>
              {run.dataset_id}@{run.dataset_version}
            </span>
            <span>Top-{run.k}</span>
            <span>{run.completed_items} completed calls</span>
            {run.synthetic ? <span>Synthetic data</span> : null}
            {isQuerySubset ? (
              <span>
                Query selection · {selectedQueryCount} quer{selectedQueryCount === 1 ? "y" : "ies"}
              </span>
            ) : null}
          </div>
        </div>
        <div className="row">
          <ToneBadge tone={runStatusTone(run.status)}>{runStatusLabel(run.status)}</ToneBadge>
          {run.synthetic ? <ToneBadge tone="warning">Not enterprise evidence</ToneBadge> : null}
        </div>
      </div>
      {providers.length > 0 ? (
        <div className="table-wrap">
          <table className="data-table">
            <caption className="sr-only">Latest benchmark metrics by provider</caption>
            <thead>
              <tr>
                <th scope="col">Provider</th>
                <th scope="col" className="num">
                  nDCG@{run.k}
                </th>
                <th scope="col" className="num">
                  Recall@{run.k}
                </th>
                <th scope="col" className="num">
                  p95 latency
                </th>
                <th scope="col" className="num">
                  Failures
                </th>
              </tr>
            </thead>
            <tbody>
              {providers.map((provider, index) => {
                const ndcg = metricValue(provider.metrics, "ndcg", run.k);
                const recall = metricValue(provider.metrics, "recall", run.k);
                return (
                  <tr key={provider.provider_id}>
                    <th scope="row">
                      <span className="row" style={{ gap: 7 }}>
                        <span
                          aria-hidden
                          style={{
                            display: "inline-block",
                            width: 8,
                            height: 8,
                            borderRadius: 4,
                            background: providerColor(index),
                            flex: "none",
                          }}
                        />
                        {provider.name}
                      </span>
                      <div className="row-tags">
                        <ToneBadge tone={provider.execution_mode === "local" ? "success" : provider.execution_mode === "fixture" ? "warning" : "brand"}>
                          {executionModeLabel(provider.execution_mode)}
                        </ToneBadge>
                        <span className="row-tag">{provider.queries_completed} completed</span>
                      </div>
                    </th>
                    <td className="num">
                      <span className="metric-strong">{formatMetric(ndcg?.value)}</span>
                      <span className="metric-ci">
                        {ndcg && ndcg.ci_low !== null && ndcg.ci_high !== null
                          ? `95% CI ${formatMetric(ndcg.ci_low)}–${formatMetric(ndcg.ci_high)}`
                          : "CI unavailable"}
                      </span>
                    </td>
                    <td className="num">
                      <span className="metric-strong">{formatMetric(recall?.value)}</span>
                    </td>
                    <td className="num">{formatMs(provider.latency.p95_ms)}</td>
                    <td className="num">
                      {provider.queries_failed === 0 ? (
                        <span className="tone-success">None</span>
                      ) : (
                        <span className="tone-danger">
                          {provider.queries_failed} · {formatPercent(provider.error_rate)}
                        </span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="small muted">This run has no completed provider calls yet.</p>
      )}
      <p className="small muted" style={{ margin: 0 }}>
        Ranking metrics are macro means over completed queries; intervals are seeded 95% percentile bootstrap
        intervals.{" "}
        {run.synthetic
          ? "This run uses synthetic data and validates machinery, not real vendor performance."
          : "Provider rankings require passing comparability checks on the run dashboard."}
      </p>
    </section>
  );
}

function ActivityPanel({ overview }: { overview: Overview }) {
  const activeRuns = overview.active_runs ?? overview.recent_runs.filter((run) => isActiveStatus(run.status));
  const recentRuns = overview.recent_runs.slice(0, 5);
  return (
    <section className="panel" aria-labelledby="activity-heading">
      <SectionHeader title="Runs and active work" note="Newest first" />
      <span className="sr-only" id="activity-heading">
        Recent runs and active evaluations
      </span>
      {activeRuns.length > 0 ? (
        <div style={{ marginBottom: 14 }}>
          <div className="page-eyebrow" style={{ marginBottom: 5 }}>
            Active evaluations
          </div>
          <div className="stack stack-sm">
            {activeRuns.map((run) => (
              <Link key={run.id} to={`/runs/${run.id}`} className="recent-run-link">
                <span className="row" style={{ justifyContent: "space-between" }}>
                  <span>{run.name}</span>
                  <ToneBadge tone={runStatusTone(run.status)}>{runStatusLabel(run.status)}</ToneBadge>
                </span>
                <span className="small muted">
                  {run.completed_items}/{run.total_items} calls finished · open the run for live progress, elapsed
                  time, and an ETA once it is reliable
                </span>
              </Link>
            ))}
          </div>
        </div>
      ) : null}
      {recentRuns.length === 0 ? (
        <EmptyBlock title="No runs yet">Completed and active benchmarks will appear here.</EmptyBlock>
      ) : (
        <ul className="alert-list" style={{ listStyle: "none" }}>
          {recentRuns.map((run) => (
            <li
              key={run.id}
              style={{
                display: "flex",
                alignItems: "flex-start",
                justifyContent: "space-between",
                gap: 12,
                padding: "8px 0",
                borderBottom: "1px solid var(--colorNeutralStroke3)",
              }}
            >
              <div style={{ minWidth: 0 }}>
                <Link to={`/runs/${run.id}`} className="recent-run-link">
                  {run.name}
                </Link>
                <div className="run-meta" style={{ marginTop: 2 }}>
                  <span>{formatDateShort(run.created_at)}</span>
                  <span>
                    {run.completed_items}/{run.total_items} calls
                  </span>
                  <span>{run.providers.length} providers</span>
                </div>
              </div>
              <ToneBadge tone={runStatusTone(run.status)}>{runStatusLabel(run.status)}</ToneBadge>
            </li>
          ))}
        </ul>
      )}
      <div className="row" style={{ marginTop: 12 }}>
        <Button appearance="subtle" size="small" onClick={() => (window.location.href = "/runs")}>
          Open all runs
        </Button>
        <span className="small muted">Status bar shows an active run even when you navigate away.</span>
      </div>
    </section>
  );
}

export function OverviewPage() {
  const navigate = useNavigate();
  const [qualityMetric, setQualityMetric] = useState<QualityMetric>("ndcg");
  const overviewQuery = useQuery({
    queryKey: ["overview"],
    queryFn: ({ signal }) => api.overview(signal),
    refetchInterval: (query) => (query.state.data?.runs.active ? 3000 : 15000),
  });

  const header = (
    <PageHeader
      eyebrow="Workbench"
      title="Overview"
      subtitle="A local, evidence-first view of retrieval quality, comparability, reliability, and cost."
      actions={
        <>
          <Button
            appearance="secondary"
            icon={<ArrowSwapRegular />}
            onClick={() => navigate("/compare")}
            disabled={!overviewQuery.data?.latest_run}
          >
            Compare
          </Button>
          <Button appearance="primary" icon={<PlayCircleRegular />} onClick={() => navigate("/benchmarks")}>
            New benchmark
          </Button>
        </>
      }
    />
  );

  if (overviewQuery.isLoading) {
    return (
      <>
        {header}
        <LoadingBlock label="Reading local workspace…" />
      </>
    );
  }
  if (!overviewQuery.data) {
    return (
      <>
        {header}
        <ErrorBlock
          message={formatApiError(overviewQuery.error)}
          onRetry={() => void overviewQuery.refetch()}
        />
      </>
    );
  }
  const overview = overviewQuery.data;
  const refreshNotice = overviewQuery.isError ? (
    <InlineNotice intent="warning" title="Live overview refresh interrupted">
      Showing the last loaded overview; a background refresh failed.{" "}
      <Button size="small" appearance="subtle" onClick={() => void overviewQuery.refetch()}>
        Retry
      </Button>
    </InlineNotice>
  ) : null;
  if (overview.datasets.count === 0) {
    return (
      <>
        {header}
        {refreshNotice}
        <div className="panel">
          <EmptyBlock
            icon={<PlugConnectedRegular />}
            title="This workspace has no datasets yet"
            action={<SeedDemoAction />}
          >
            This workspace is initialized but contains no datasets. Load the deterministic synthetic demo to
            explore the app, or import your own dataset from the Datasets page or CLI. The app never downloads
            datasets or uploads workspace data on its own unless you choose an action.
          </EmptyBlock>
        </div>
      </>
    );
  }

  const latestRun = overview.latest_run;
  const latestSelectedQueryCount = latestRun?.selected_query_count ?? 0;
  const latestRunIsQuerySubset = Boolean(
    latestRun
    && latestSelectedQueryCount > 0
    && latestRun.dataset_query_count != null
    && latestSelectedQueryCount < latestRun.dataset_query_count,
  );
  const latestK = latestRun?.k ?? 0;
  const latestProvider = overview.latest_providers.find(
    (provider) => metricValue(provider.metrics, "ndcg", latestK)?.value !== undefined,
  );
  const latestNdcg = latestProvider ? metricValue(latestProvider.metrics, "ndcg", latestK) : undefined;
  const currentLatency = overview.latest_providers.length
    ? overview.performance_trend.slice(-overview.latest_providers.length)
    : [];
  const qualityPoints = toTrendPoints(overview.quality_trend, qualityMetric);
  const performancePoints: TrendPoint[] = overview.performance_trend.map((point) => ({
    run_id: point.run_id,
    run_name: point.run_name,
    created_at: point.created_at,
    provider_id: point.provider_id,
    provider_key: point.provider_key,
    execution_mode: point.execution_mode,
    k: point.k,
    dataset_id: point.dataset_id,
    dataset_version: point.dataset_version,
    dataset_sha256: point.dataset_sha256,
    synthetic: point.synthetic,
    queries_completed: point.queries_completed,
    queries_attempted: point.queries_attempted,
    queries_failed: point.queries_failed,
    provider_name: point.provider_name,
    value: point.p95_ms,
  }));
  const latestLatency = overview.latest_providers.map((provider) => ({
    name: provider.name,
    p50_ms: provider.latency.p50_ms,
    p95_ms: provider.latency.p95_ms,
  }));
  const throughputPoints: TrendPoint[] = overview.performance_trend.map((point) => ({
    run_id: point.run_id,
    run_name: point.run_name,
    created_at: point.created_at,
    provider_id: point.provider_id,
    provider_key: point.provider_key,
    execution_mode: point.execution_mode,
    k: point.k,
    dataset_id: point.dataset_id,
    dataset_version: point.dataset_version,
    dataset_sha256: point.dataset_sha256,
    synthetic: point.synthetic,
    queries_completed: point.queries_completed,
    queries_attempted: point.queries_attempted,
    queries_failed: point.queries_failed,
    provider_name: point.provider_name,
    value: point.completed_calls_per_second ?? null,
  }));

  return (
    <>
      {header}
      <div className="stack">
        {refreshNotice}
        {latestRun?.synthetic || overview.quality_trend.some((point) => point.synthetic) ? (
          <InlineNotice intent="warning" title="You are looking at synthetic sample evidence">
            The seeded enterprise corpus is intentionally artificial. Its trends validate benchmark machinery and
            regression behavior; they are not evidence of real Microsoft 365, Copilot, Work IQ, Graph Search, or
            vendor performance. Live Microsoft adapters remain unverified without tenant credentials.
          </InlineNotice>
        ) : null}

        {latestRunIsQuerySubset && latestRun ? (
          <InlineNotice intent="warning" title="Latest benchmark is a query-subset run">
            The latest completed run covers {latestSelectedQueryCount} selected query{" "}
            {latestSelectedQueryCount === 1 ? "ID" : "IDs"}, not the full dataset. All providers ran only on
            that subset; comparisons use completed queries shared by both sides. Open the run dashboard for full
            disclosure.
          </InlineNotice>
        ) : null}
        {overview.regression_alerts.length > 0 ? (
          <section aria-labelledby="regression-heading">
            <SectionHeader
              title="Regression alerts"
              note="Threshold-crossing paired nDCG change in the latest run; review before attributing cause"
            />
            <span className="sr-only" id="regression-heading">
              Regression alerts
            </span>
            <ul className="alert-list">
              {overview.regression_alerts.map((alert) => (
                <li className="alert-row" key={alert.id}>
                  <WarningRegular aria-hidden />
                  <div>
                    <p className="alert-title">{alert.title}</p>
                    <p className="alert-detail">{alert.detail}</p>
                  </div>
                  <Button
                    appearance="subtle"
                    size="small"
                    icon={<ArrowRightRegular />}
                    iconPosition="after"
                    onClick={() => navigate(`/runs/${alert.run_id}`)}
                  >
                    Review run
                  </Button>
                </li>
              ))}
            </ul>
          </section>
        ) : null}

        <div className="stat-grid">
          <div className="stat-tile">
            <div className="stat-label">Datasets</div>
            <div className="stat-value">{overview.datasets.count}</div>
            <p className="stat-detail">
              {overview.datasets.queries.toLocaleString()} queries · {overview.datasets.documents.toLocaleString()} documents ·{" "}
              {overview.datasets.judgments.toLocaleString()} judgments
            </p>
          </div>
          <div className="stat-tile">
            <div className="stat-label">Providers</div>
            <div className="stat-value">
              {overview.providers.local_ready}
              <small>local baselines ready</small>
            </div>
            <p className="stat-detail">
              {overview.providers.built_in} built in · {overview.providers.live_verified} live tenant verified
            </p>
          </div>
          <div className="stat-tile">
            <div className="stat-label">Benchmark runs</div>
            <div className="stat-value">{overview.runs.total}</div>
            <p className="stat-detail">
              {overview.runs.completed} complete · {overview.runs.active} active or paused · {overview.runs.failed} failed
            </p>
          </div>
          <div className="stat-tile">
            <div className="stat-label">Latest nDCG@{latestK || "K"}</div>
            <div className="stat-value">
              {formatMetric(latestNdcg?.value)}
              <small>{latestProvider ? latestProvider.name : "awaiting run"}</small>
            </div>
            <p className="stat-detail">
              {latestNdcg && latestNdcg.ci_low !== null && latestNdcg.ci_high !== null
                ? `95% CI ${formatMetric(latestNdcg.ci_low)}–${formatMetric(latestNdcg.ci_high)} · macro mean`
                : "No completed provider result yet."}
            </p>
          </div>
        </div>

        <div className="grid-2 overview-top-grid">
          <LatestRunPanel overview={overview} />
          <ActivityPanel overview={overview} />
        </div>

        <section className="panel" aria-labelledby="quality-heading">
          <SectionHeader
            title="Quality trend"
            note="Per-run macro means; lines are separated by provider identity, execution mode, and top-K"
            actions={
              <TabList
                size="small"
                selectedValue={qualityMetric}
                onTabSelect={(_, data) => setQualityMetric(data.value as QualityMetric)}
                aria-label="Choose retrieval metric for quality trend"
              >
                {(Object.keys(QUALITY_LABELS) as QualityMetric[]).map((metric) => (
                  <Tab key={metric} value={metric}>
                    {QUALITY_LABELS[metric]}
                  </Tab>
                ))}
              </TabList>
            }
          />
          <span className="sr-only" id="quality-heading">
            Quality trend
          </span>
          <MetricTrendChart
            title={`${QUALITY_LABELS[qualityMetric]} over recent runs, by provider and top-K`}
            description="Each line is one provider identity (including execution mode and top-K) across completed runs in this workspace. Runs at different K, providers, or execution modes never share a line and are not a vendor ranking; synthetic, fixture, and comparability limitations still apply to the underlying runs."
            points={qualityPoints}
          />
        </section>

        <div className="grid-2">
          <section className="panel" aria-labelledby="performance-heading">
            <SectionHeader title="Performance trend" note="p95 client call latency per run" />
            <span className="sr-only" id="performance-heading">
              Performance trend
            </span>
            <PerformanceTrendChart
              title="p95 client call latency over recent runs, by provider and top-K"
              description="Client wall time for provider calls, including adapter overhead and bounded retries. Lines never merge different provider identities, execution modes, or top-K. Lower is better; this is not server-side latency."
              points={performancePoints}
            />
          </section>
          <section className="panel" aria-labelledby="latest-latency-heading">
            <SectionHeader title="Latest run performance" note="Observed locally; lower is better" />
            <span className="sr-only" id="latest-latency-heading">
              Latest run performance
            </span>
            <ProviderLatencyChart data={latestLatency} />
            {latestRun ? (
              <div className="row" style={{ marginTop: 10 }}>
                <Button
                  appearance="subtle"
                  size="small"
                  icon={<ArrowRightRegular />}
                  iconPosition="after"
                  onClick={() => navigate(`/runs/${latestRun.id}`)}
                >
                  Inspect all responses, errors, and costs
                </Button>
              </div>
            ) : null}
          </section>
        </div>

        <section className="panel" aria-labelledby="throughput-trend-heading">
          <SectionHeader
            title="Throughput trend"
            note="Observed completed calls per second over each run's provider window"
          />
          <span className="sr-only" id="throughput-trend-heading">
            Throughput trend
          </span>
          <PerformanceTrendChart
            title="Observed completed calls per second over recent runs, by provider and top-K"
            description="Completed calls divided by the provider's earliest recorded start to latest recorded finish among timestamped completed or failed calls. The observed window includes this run's concurrency, retries, pause gaps and scheduling overhead. It is not an intrinsic provider limit or a like-for-like capacity comparison when concurrency differs."
            points={throughputPoints}
            formatValue={(value) => (value === null ? "—" : `${formatMetric(value, 2)} calls/s`)}
            unitLabel="Unit: calls/s"
            valueDescription="Observed-window throughput; not an intrinsic provider limit. Higher is not always better because concurrency and workload can differ."
            emptyMessage="Run at least one benchmark to start a throughput trend."
            dataCaption="Observed completed calls per second per run and provider. The timing window is run-specific."
          />
        </section>

        <section className="panel" aria-labelledby="readiness-heading">
          <SectionHeader
            title="Provider readiness"
            note="Capabilities and verification status are explicit; a fixture is not a live measurement"
            actions={
              <Button appearance="subtle" size="small" onClick={() => navigate("/providers")}>
                Provider Manager
              </Button>
            }
          />
          <span className="sr-only" id="readiness-heading">
            Provider readiness
          </span>
          <div className="grid-3">
            <div>
              <div className="page-eyebrow">Local reference baselines</div>
              <p className="small" style={{ marginBottom: 4 }}>
                BM25, hashed-vector, hybrid RRF, and lexical-rerank providers build against the frozen corpus
                in-process.
              </p>
              <ToneBadge tone="success">{overview.providers.local_ready} ready now</ToneBadge>
            </div>
            <div>
              <div className="page-eyebrow">Microsoft adapters</div>
              <p className="small" style={{ marginBottom: 4 }}>
                Copilot Retrieval, Graph Search, and Work IQ retrieve have raw-shape fixture tests. Live tenant
                execution requires delegated credentials and admin consent.
              </p>
              <p className="small muted" style={{ marginTop: 0, marginBottom: 4 }}>
                Configuration reproducibility only: external Microsoft 365 index state, freshness, service
                versions and permission trimming cannot be frozen by this workspace. Treat reruns as new
                observations and review comparability warnings.
              </p>
              <ToneBadge tone="warning">Live tenant unverified</ToneBadge>
            </div>
            <div>
              <div className="page-eyebrow">Data boundary</div>
              <p className="small" style={{ marginBottom: 4 }}>
                Datasets, run checkpoints, traces, and reports stay in this workspace. No cloud backend is
                required; the authenticated API is loopback only.
              </p>
              <ToneBadge tone="success">Local-first</ToneBadge>
            </div>
          </div>
        </section>
      </div>
    </>
  );
}
