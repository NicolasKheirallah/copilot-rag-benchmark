import {
  Button,
  Input,
  ProgressBar,
  Tab,
  TabList,
} from "@fluentui/react-components";
import {
  ArrowClockwiseRegular,
  ArrowDownloadRegular,
  ArrowLeftRegular,
  ArrowSwapRegular,
  PauseRegular,
  PlayCircleRegular,
  SearchRegular,
  StopRegular,
} from "@fluentui/react-icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api, formatApiError } from "../api/client";
import type {
  MetricSummary,
  ProviderSummary,
  QueryMatrixRow,
  RunDetail,
  RunStatus,
  ThresholdSensitivityResponse,
} from "../api/types";
import {
  ProviderLatencyChart,
  ProviderMetricChart,
} from "../components/charts";
import { ComparabilityPanel } from "../components/ComparabilityPanel";
import { QueryInspector } from "../components/QueryInspector";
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
  errorRemediation,
  executionModeLabel,
  formatDateTime,
  formatDuration,
  formatMetric,
  formatMs,
  formatPercent,
  humanizeCategory,
  humanizeToken,
  isActiveStatus,
  isTerminalStatus,
  metricValue,
  runStatusLabel,
  runStatusTone,
} from "../lib/format";
import { searchParamsWithQuery } from "../lib/url";

type DashboardTab = "results" | "methods" | "costs";
type QuerySort = "dataset" | "worst" | "best";
type ChartMetric =
  | "ndcg"
  | "recall"
  | "capped_recall"
  | "mrr"
  | "precision"
  | "map"
  | "r_precision"
  | "duplicate_rate"
  | "missing_source_rate";

const CHART_METRICS: Array<{ key: ChartMetric; label: string; description: string; higherIsBetter: boolean }> = [
  { key: "ndcg", label: "nDCG", description: "Graded relevance with exponential gain; ideal ranking from qrels.", higherIsBetter: true },
  { key: "recall", label: "Recall", description: "Share of judged relevant documents retrieved in the top K.", higherIsBetter: true },
  { key: "capped_recall", label: "Capped recall", description: "Relevant documents in top K divided by min(R, K): recall normalized to the maximum attainable at this K; undefined for R=0.", higherIsBetter: true },
  { key: "mrr", label: "MRR", description: "Reciprocal rank of the first judged relevant result.", higherIsBetter: true },
  { key: "precision", label: "Precision", description: "Relevant documents in top K divided by K.", higherIsBetter: true },
  { key: "map", label: "MAP", description: "Average precision at relevant ranks, divided by min(R, K).", higherIsBetter: true },
  { key: "r_precision", label: "R-Precision", description: "Capped R-Precision@K: precision among the top min(R, K) ranked slots; undefined for R=0 or unranked.", higherIsBetter: true },
  { key: "duplicate_rate", label: "Duplicate rate", description: "Fraction of returned hits that repeat a mapped document id. Lower is better.", higherIsBetter: false },
  { key: "missing_source_rate", label: "Missing-source rate", description: "Fraction of hits with neither a mapped corpus document nor a source URL. Lower is better.", higherIsBetter: false },
];

function hasFailedCall(row: QueryMatrixRow): boolean {
  return Object.values(row.providers).some((cell) => cell.status === "failed");
}

function formatWindowSeconds(value: number | null | undefined): string {
  return value === null || value === undefined ? "—" : `${value.toFixed(3)} s`;
}

function metricEvidence(metric: MetricSummary | undefined): string {
  if (!metric) return "—";
  const missing = metric.missing ? ` · ${metric.missing} missing` : "";
  return `n=${metric.n}${missing}`;
}

function ProviderMetricCell({ metric }: { metric: MetricSummary | undefined }) {
  if (!metric) return <>—</>;
  return (
    <>
      <span>{formatMetric(metric.value)}</span>
      <span className="metric-ci">{metricEvidence(metric)}</span>
      {(metric.failure_penalized_failed_queries ?? 0) > 0 ? (
        <span className="metric-ci">
          ITT {formatMetric(metric.failure_penalized_mean)} · n={metric.failure_penalized_n}
          {metric.failure_penalized_ineligible_failed_queries
            ? ` · ${metric.failure_penalized_ineligible_failed_queries} ineligible`
            : ""}
        </span>
      ) : null}
    </>
  );
}

function providerMetric(provider: ProviderSummary, base: string, k: number): MetricSummary | undefined {
  const metric = metricValue(provider.metrics, base, k);
  return metric;
}

function MetricsTable({ detail }: { detail: RunDetail }) {
  const k = detail.run.config.k;
  return (
    <div className="table-wrap">
      <table className="data-table">
        <caption className="sr-only">Retrieval and reliability summary by provider</caption>
        <thead>
          <tr>
            <th scope="col">Provider</th>
            <th scope="col" className="num">Completed</th>
            <th scope="col" className="num">nDCG@{k}</th>
            <th scope="col" className="num">Recall@{k}</th>
            <th scope="col" className="num">MRR@{k}</th>
            <th scope="col" className="num">MAP@{k}</th>
            <th scope="col" className="num">Precision@{k}</th>
            <th scope="col" className="num">Duplicate rate</th>
            <th scope="col" className="num">Missing-source rate</th>
            <th scope="col" className="num">p95 latency</th>
            <th scope="col" className="num">Failures</th>
          </tr>
        </thead>
        <tbody>
          {detail.providers.map((provider) => {
            const ndcg = metricValue(provider.metrics, "ndcg", k);
            const recall = metricValue(provider.metrics, "recall", k);
            return (
              <tr key={provider.provider_id}>
                <th scope="row">
                  <div className="provider-name-cell">
                    <span className="provider-name-main">
                      {provider.name}
                      <ToneBadge
                        tone={
                          provider.execution_mode === "local"
                            ? "success"
                            : provider.execution_mode === "fixture"
                              ? "warning"
                              : "brand"
                        }
                      >
                        {executionModeLabel(provider.execution_mode)}
                      </ToneBadge>
                    </span>
                    <span className="provider-sub">{provider.provider_id}</span>
                  </div>
                </th>
                <td className="num">
                  {provider.queries_completed}/{provider.queries_attempted}
                </td>
                <td className="num">
                  <span className="metric-strong">{formatMetric(ndcg?.value)}</span>
                  <span className="metric-ci">
                    {ndcg && ndcg.ci_low !== null && ndcg.ci_high !== null
                      ? `95% CI ${formatMetric(ndcg.ci_low)}–${formatMetric(ndcg.ci_high)}`
                      : "CI unavailable"}
                  </span>
                  <span className="metric-ci">{metricEvidence(ndcg)}</span>
                  {ndcg && (ndcg.failure_penalized_failed_queries ?? 0) > 0 ? (
                    <span className="metric-ci">
                      ITT {formatMetric(ndcg.failure_penalized_mean)} · n={ndcg.failure_penalized_n}
                      {ndcg.failure_penalized_ineligible_failed_queries
                        ? ` · ${ndcg.failure_penalized_ineligible_failed_queries} ineligible`
                        : ""}
                    </span>
                  ) : null}
                </td>
                <td className="num">
                  <span className="metric-strong">{formatMetric(recall?.value)}</span>
                  <span className="metric-ci">
                    {recall && recall.ci_low !== null && recall.ci_high !== null
                      ? `95% CI ${formatMetric(recall.ci_low)}–${formatMetric(recall.ci_high)}`
                      : "CI unavailable"}
                  </span>
                  <span className="metric-ci">{metricEvidence(recall)}</span>
                  {recall && (recall.failure_penalized_failed_queries ?? 0) > 0 ? (
                    <span className="metric-ci">
                      ITT {formatMetric(recall.failure_penalized_mean)} · n={recall.failure_penalized_n}
                      {recall.failure_penalized_ineligible_failed_queries
                        ? ` · ${recall.failure_penalized_ineligible_failed_queries} ineligible`
                        : ""}
                    </span>
                  ) : null}
                </td>
                <td className="num"><ProviderMetricCell metric={providerMetric(provider, "mrr", k)} /></td>
                <td className="num"><ProviderMetricCell metric={providerMetric(provider, "map", k)} /></td>
                <td className="num"><ProviderMetricCell metric={providerMetric(provider, "precision", k)} /></td>
                <td className="num"><ProviderMetricCell metric={providerMetric(provider, "duplicate_rate", k)} /></td>
                <td className="num"><ProviderMetricCell metric={providerMetric(provider, "missing_source_rate", k)} /></td>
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
  );
}

function QueryExplorer({
  detail,
  onInspect,
}: {
  detail: RunDetail;
  onInspect: (queryId: string) => void;
}) {
  const k = detail.run.config.k;
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("all");
  const [failedOnly, setFailedOnly] = useState(false);
  const [sort, setSort] = useState<QuerySort>("dataset");
  const [queryRenderLimit, setQueryRenderLimit] = useState(100);
  useEffect(() => {
    setQueryRenderLimit(100);
  }, [search, category, failedOnly]);
  const categories = useMemo(
    () => [...new Set(detail.query_results.map((row) => row.category))].sort(),
    [detail.query_results],
  );
  const rows = useMemo(() => {
    const needle = search.trim().toLowerCase();
    const filtered = detail.query_results.filter((row) => {
      const matchesSearch =
        !needle || `${row.query_id} ${row.text} ${row.category} ${row.language}`.toLowerCase().includes(needle);
      const matchesCategory = category === "all" || row.category === category;
      const matchesFailure = !failedOnly || hasFailedCall(row);
      return matchesSearch && matchesCategory && matchesFailure;
    });
    if (sort === "dataset") return filtered;
    const primaryProvider = detail.providers[0]?.provider_id;
    const indexed = filtered.map((row, index) => ({ row, index }));
    indexed.sort((a, b) => {
      const aValue = primaryProvider ? a.row.providers[primaryProvider]?.metrics[`ndcg@${k}`] : null;
      const bValue = primaryProvider ? b.row.providers[primaryProvider]?.metrics[`ndcg@${k}`] : null;
      if (aValue === null || aValue === undefined) {
        if (bValue === null || bValue === undefined) return a.index - b.index;
        return -1;
      }
      if (bValue === null || bValue === undefined) return 1;
      return sort === "worst" ? aValue - bValue : bValue - aValue;
    });
    return indexed.map((entry) => entry.row);
  }, [category, detail.providers, detail.query_results, failedOnly, k, search, sort]);

  return (
    <section className="panel" aria-labelledby="query-explorer-heading">
      <SectionHeader
        title="Query explorer"
        note="Open a query to inspect retrieved evidence, judgments, metrics, raw payloads, and timing"
      />
      <span className="sr-only" id="query-explorer-heading">
        Query explorer
      </span>
      <div className="table-toolbar">
        <div className="table-toolbar-group">
          <Input
            value={search}
            onChange={(_, data) => setSearch(data.value)}
            placeholder="Search query text, id, category…"
            aria-label="Search benchmark queries"
            contentBefore={<SearchRegular />}
          />
          <select
            className="native-select"
            aria-label="Filter by query category"
            value={category}
            onChange={(event) => setCategory(event.target.value)}
          >
            <option value="all">All categories ({detail.query_results.length})</option>
            {categories.map((item) => (
              <option key={item} value={item}>
                {humanizeCategory(item)}
              </option>
            ))}
          </select>
          <label className="small row" style={{ gap: 5, cursor: "pointer" }}>
            <input
              type="checkbox"
              checked={failedOnly}
              onChange={(event) => setFailedOnly(event.target.checked)}
            />
            Failures only
          </label>
          <select
            className="native-select"
            aria-label="Sort queries"
            value={sort}
            onChange={(event) => setSort(event.target.value as QuerySort)}
          >
            <option value="dataset">Dataset order</option>
            <option value="worst">Lowest nDCG first ({detail.providers[0]?.name ?? "first provider"})</option>
            <option value="best">Highest nDCG first ({detail.providers[0]?.name ?? "first provider"})</option>
          </select>
        </div>
        <span className="table-count">
          Showing {Math.min(rows.length, queryRenderLimit)} of {detail.query_results.length} queries
        </span>
      </div>
      {rows.length === 0 ? (
        <EmptyBlock title="No query matches these filters">
          Clear the search, category, or failures-only filter to see more evidence.
        </EmptyBlock>
      ) : (
        <div className="table-wrap">
          <table className="data-table">
            <caption className="sr-only">Query-level metrics and status for each provider</caption>
            <thead>
              <tr>
                <th scope="col">Query</th>
                <th scope="col">Category</th>
                {detail.providers.map((provider) => (
                  <th scope="col" className="num" key={provider.provider_id}>
                    {provider.name}
                    <span className="metric-ci" style={{ fontWeight: 500 }}>
                      nDCG / Recall @{k}
                    </span>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.slice(0, queryRenderLimit).map((row) => (
                <tr key={row.query_id}>
                  <td>
                    <Button
                      appearance="subtle"
                      className="query-open-button"
                      onClick={() => onInspect(row.query_id)}
                      aria-label={`Inspect query: ${row.text}`}
                    >
                      {row.text}
                    </Button>
                    <div className="row-tags">
                      <span className="query-id" style={{ marginTop: 0 }}>{row.query_id}</span>
                      <span className="row-tag">{row.language}</span>
                      {Object.keys(row.filters).length > 0 ? <span className="row-tag">· filtered</span> : null}
                      {row.has_access_context ? <span className="row-tag">· access context</span> : null}
                    </div>
                  </td>
                  <td>
                    {humanizeCategory(row.category)}
                    <span className="metric-ci">{humanizeToken(row.difficulty)}</span>
                  </td>
                  {detail.providers.map((provider) => {
                    const cell = row.providers[provider.provider_id];
                    if (!cell) {
                      return (
                        <td className="num muted" key={provider.provider_id}>
                          no item
                        </td>
                      );
                    }
                    if (cell.status === "failed") {
                      return (
                        <td className="num" key={provider.provider_id}>
                          <span className="tone-danger">
                            failed
                            {cell.error?.code ? ` · ${cell.error.code}` : ""}
                          </span>
                        </td>
                      );
                    }
                    if (cell.status !== "completed") {
                      return (
                        <td className="num muted" key={provider.provider_id}>
                          {cell.status}
                        </td>
                      );
                    }
                    const ndcg = cell.metrics[`ndcg@${k}`];
                    const recall = cell.metrics[`recall@${k}`];
                    return (
                      <td className="num" key={provider.provider_id}>
                        <span className="metric-strong">
                          {formatMetric(ndcg)} / {formatMetric(recall)}
                        </span>
                        <span className="metric-ci">
                          {cell.retrieved_count} retrieved · {cell.relevant_count} relevant
                        </span>
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
          {rows.length > queryRenderLimit ? (
            <div className="row" style={{ padding: "10px 12px", alignItems: "center" }}>
              <Button appearance="secondary" onClick={() => setQueryRenderLimit((limit) => limit + 100)}>
                Show 100 more queries
              </Button>
              <span className="small muted">
                {rows.length - queryRenderLimit} remaining; rows render in 100-query windows.
              </span>
            </div>
          ) : null}
        </div>
      )}
      <p className="small muted" style={{ marginTop: 10, marginBottom: 0 }}>
        Query-level values are shown without confidence intervals — the unit of observation is one query. Unjudged
        retrieved documents count as non-relevant; failed provider calls leave that provider&apos;s value undefined and
        are excluded from the macro mean while still contributing to error rate.
      </p>
    </section>
  );
}

function ResultsTab({
  detail,
  onInspect,
}: {
  detail: RunDetail;
  onInspect: (queryId: string) => void;
}) {
  const k = detail.run.config.k;
  const [chartMetric, setChartMetric] = useState<ChartMetric>("ndcg");
  const selectedChart = CHART_METRICS.find((item) => item.key === chartMetric) ?? CHART_METRICS[0];
  const completedCalls = detail.totals.calls_completed;
  if (completedCalls === 0) {
    return (
      <div className="stack">
        <ComparabilityPanel report={detail.comparability} />
        <div className="panel">
          <EmptyBlock
            icon={<PlayCircleRegular />}
            title={detail.totals.calls_failed > 0 ? "No provider call completed successfully" : "No results are checkpointed yet"}
          >
            {detail.totals.calls_failed > 0
              ? "Open the failures in the query explorer below, inspect the error codes, and correct provider credentials, limits, or configuration. Metrics remain undefined rather than being filled with zeros."
              : "This run is queued or still in progress. Results will appear here as each query/provider pair completes; every completed call is already durable."}
          </EmptyBlock>
        </div>
        <QueryExplorer detail={detail} onInspect={onInspect} />
      </div>
    );
  }
  const chartData = detail.providers.map((provider) => {
    const metric = metricValue(provider.metrics, chartMetric, k);
    return {
      name: provider.name,
      value: metric?.value ?? null,
      ciLow: metric?.ci_low ?? null,
      ciHigh: metric?.ci_high ?? null,
      validN: metric?.n,
      missing: metric?.missing,
      ittMean: metric?.failure_penalized_mean,
      ittN: metric?.failure_penalized_n,
      failedPenalized: metric?.failure_penalized_failed_queries,
      ineligibleFailed: metric?.failure_penalized_ineligible_failed_queries,
    };
  });
  return (
    <div className="stack">
      <ComparabilityPanel report={detail.comparability} />
      {detail.run.status === "completed_with_errors" ? (
        <InlineNotice intent="warning" title="Some provider calls failed">
          Headline means use only completed queries with a defined metric and report valid n. A separate intent-to-treat
          (ITT) mean is shown for nDCG and recall, penalizing failed calls as 0 for higher-is-better metrics and 1 for
          lower-is-better rates when the metric is structurally eligible. Failed calls stay visible in the query explorer
          and count toward error rate.
        </InlineNotice>
      ) : null}
      <section className="panel" aria-labelledby="summary-table-heading">
        <SectionHeader
          title="Provider metrics"
          note="Macro means over completed queries unless labelled ITT; intervals are seeded 95% bootstrap CIs"
        />
        <span className="sr-only" id="summary-table-heading">
          Provider metrics
        </span>
        <MetricsTable detail={detail} />
        <p className="small muted" style={{ marginTop: 10, marginBottom: 0 }}>
          Values use qrels and returned order, not native score magnitudes. Duplicate and missing-source rates are lower-is-better.
          Coverage is cross-query set-union micro coverage over completed responses, not a per-query recall mean; it can stay high
          when relevant documents are swapped between queries. It appears in JSON/HTML reports without a bootstrap interval.
          Rank-sensitive metrics are undefined for unranked responses. Review the comparability panel before treating any difference as a ranking.
        </p>
      </section>
      <ThresholdSensitivityPanel runId={detail.run.id} />
      <section className="panel" aria-labelledby="quality-chart-heading">
        <SectionHeader
          title="Quality profile"
          note={`Top-${k}; hover/focus a bar for its value, or expand the accessible data table`}
          actions={
            <TabList
              size="small"
              selectedValue={chartMetric}
              onTabSelect={(_, data) => setChartMetric(data.value as ChartMetric)}
              aria-label="Retrieval metric to chart"
            >
              {CHART_METRICS.map((item) => (
                <Tab key={item.key} value={item.key}>
                  {item.label}
                </Tab>
              ))}
            </TabList>
          }
        />
        <span className="sr-only" id="quality-chart-heading">
          Quality profile by provider
        </span>
        <ProviderMetricChart
          title={`${selectedChart.label}@${k} by provider`}
          description={`${selectedChart.description} ${selectedChart.higherIsBetter ? "Higher is better." : "Lower is better."} Bar length is descriptive, not a league-table claim.`}
          data={chartData}
          unit="0–1"
          higherIsBetter={selectedChart.higherIsBetter}
        />
      </section>
      <QueryExplorer detail={detail} onInspect={onInspect} />
    </div>
  );
}

function MethodsTab({ detail }: { detail: RunDetail }) {
  const run = detail.run;
  return (
    <div className="stack">
      <section className="panel" aria-labelledby="limitations-heading">
        <SectionHeader title="Limitations and interpretation guardrails" note="Read before reusing a result" />
        <span className="sr-only" id="limitations-heading">
          Limitations and interpretation guardrails
        </span>
        <ul style={{ margin: 0, paddingLeft: 20 }}>
          {detail.limitations.map((limitation) => (
            <li key={limitation} className="small" style={{ marginBottom: 7 }}>
              {limitation}
            </li>
          ))}
        </ul>
      </section>
      <section className="panel" aria-labelledby="definitions-heading">
        <SectionHeader title="Metric definitions" note="Conventions implemented and unit-tested by the local engine" />
        <span className="sr-only" id="definitions-heading">
          Metric definitions
        </span>
        <dl style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 280px), 1fr))", gap: "10px 22px", margin: 0 }}>
          {Object.entries(detail.metric_definitions).map(([key, definition]) => (
            <div key={key}>
              <dt style={{ fontSize: 12.5, fontWeight: 650, marginBottom: 2 }}>{key}</dt>
              <dd className="small muted" style={{ margin: 0 }}>{definition}</dd>
            </div>
          ))}
        </dl>
        <p className="small muted" style={{ marginTop: 12, marginBottom: 0 }}>
          Duplicate mapped hits and unmapped hits keep zero-gain rank slots; later results are never promoted.
          Precision divides by K. Recall-type metrics are undefined when a query has no positive relevant judgment.
          nDCG uses exponential gain (2^grade − 1) and discount 1/log2(rank + 1); unjudged documents have zero gain.
          MRR, MAP and nDCG are undefined for responses declared unranked. Ordinary means exclude failures and report valid n;
          the separately labelled intent-to-treat mean penalizes eligible failed calls, never silently dropping them.
        </p>
      </section>
      <div className="grid-2">
        <section className="panel" aria-labelledby="repro-heading">
          <SectionHeader title="Reproducibility snapshot" note="Frozen at run creation" />
          <span className="sr-only" id="repro-heading">
            Reproducibility snapshot
          </span>
          <dl className="environ-grid">
            <div className="key-value">
              <dt>Dataset snapshot</dt>
              <dd>
                {run.config.dataset_id}@{run.config.dataset_version}
              </dd>
            </div>
            <div className="key-value">
              <dt>Content SHA-256</dt>
              <dd><code>{run.config.dataset_sha256}</code></dd>
            </div>
            <div className="key-value">
              <dt>Top-K / seed</dt>
              <dd>{run.config.k} / {run.config.seed}</dd>
            </div>
            <div className="key-value">
              <dt>Bootstrap samples</dt>
              <dd>{run.config.bootstrap_samples}</dd>
            </div>
            <div className="key-value">
              <dt>Concurrency / retries</dt>
              <dd>{run.config.concurrency} / {run.config.max_retries}</dd>
            </div>
            <div className="key-value">
              <dt>Raw response storage</dt>
              <dd>{run.config.store_raw_responses ? "enabled locally" : "disabled"}</dd>
            </div>
            <div className="key-value">
              <dt>Relevance threshold</dt>
              <dd>grade ≥ {run.config.relevance_threshold}</dd>
            </div>
            <div className="key-value">
              <dt>Unjudged documents</dt>
              <dd>non-relevant (zero gain)</dd>
            </div>
          </dl>
        </section>
        <section className="panel" aria-labelledby="environment-heading">
          <SectionHeader title="Environment" note="Recorded with the run; not a substitute for a lockfile" />
          <span className="sr-only" id="environment-heading">
            Environment snapshot
          </span>
          <dl className="environ-grid">
            <div className="key-value">
              <dt>Application</dt>
              <dd>{run.environment.app_version}</dd>
            </div>
            <div className="key-value">
              <dt>Python</dt>
              <dd>{run.environment.python_version}</dd>
            </div>
            <div className="key-value">
              <dt>Platform</dt>
              <dd>{run.environment.platform}</dd>
            </div>
            <div className="key-value">
              <dt>Machine</dt>
              <dd>{run.environment.machine}</dd>
            </div>
            <div className="key-value">
              <dt>Captured at</dt>
              <dd>{formatDateTime(run.environment.captured_at)}</dd>
            </div>
            <div className="key-value">
              <dt>Git commit</dt>
              <dd>{run.environment.git_commit || "not recorded"}</dd>
            </div>
          </dl>
        </section>
      </div>
      <section className="panel" aria-labelledby="config-snapshot-heading">
        <SectionHeader title="Provider configuration snapshot" note="Non-secret settings captured with the run" />
        <span className="sr-only" id="config-snapshot-heading">
          Provider configuration snapshot
        </span>
        <div className="stack stack-sm">
          {detail.providers.map((provider) => (
            <details className="doc-row" key={provider.provider_id}>
              <summary>
                <span className="doc-row-title">
                  {provider.name} <code>{provider.provider_id}</code>
                </span>
                <span className="doc-row-meta">
                  {provider.provider_key} · {provider.execution_mode}
                </span>
              </summary>
              <div className="doc-row-body">
                <div className="key-value-grid" style={{ marginBottom: 8 }}>
                  <div className="key-value">
                    <dt>Corpus binding</dt>
                    <dd><code>{provider.config_public.corpus_binding ?? "not declared"}</code></dd>
                  </div>
                  <div className="key-value">
                    <dt>Indexing status</dt>
                    <dd>{provider.config_public.indexing_status}</dd>
                  </div>
                  <div className="key-value">
                    <dt>Index freshness</dt>
                    <dd>{provider.config_public.index_freshness ?? "not declared"}</dd>
                  </div>
                  <div className="key-value">
                    <dt>Index snapshot (declared)</dt>
                    <dd>
                      {provider.config_public.index_snapshot_id
                        ? `${provider.config_public.index_snapshot_id}${provider.config_public.index_snapshot_sha256 ? ` / ${provider.config_public.index_snapshot_sha256.slice(0, 12)}…` : ""}`
                        : "not declared"}
                    </dd>
                  </div>
                </div>
                <pre className="raw-pre" style={{ maxHeight: 220 }}>
                  {JSON.stringify(provider.config_public.settings, null, 2)}
                </pre>
              </div>
            </details>
          ))}
        </div>
      </section>
    </div>
  );
}

function CostsTab({ detail }: { detail: RunDetail }) {
  return (
    <div className="stack">
      <section className="panel" aria-labelledby="latency-chart-heading">
        <SectionHeader
          title="Client call latency"
          note="End-to-end local wall time including adapter overhead and bounded retries"
        />
        <span className="sr-only" id="latency-chart-heading">
          Client call latency
        </span>
        <ProviderLatencyChart
          data={detail.providers.map((provider) => ({
            name: provider.name,
            p50_ms: provider.latency.p50_ms,
            p95_ms: provider.latency.p95_ms,
          }))}
        />
      </section>
      <section className="panel" aria-labelledby="throughput-heading">
        <SectionHeader
          title="Observed call throughput"
          note="Completed or failed calls over each provider's recorded start-to-finish window"
        />
        <span className="sr-only" id="throughput-heading">
          Observed call throughput
        </span>
        <div className="table-wrap">
          <table className="data-table">
            <caption className="sr-only">Observed call throughput by provider</caption>
            <thead>
              <tr>
                <th scope="col">Provider</th>
                <th scope="col" className="num">Completed in window</th>
                <th scope="col" className="num">Terminal in window</th>
                <th scope="col" className="num">Observed window</th>
                <th scope="col" className="num">Completed/s</th>
                <th scope="col" className="num">Terminal/s</th>
              </tr>
            </thead>
            <tbody>
              {detail.providers.map((provider) => (
                <tr key={provider.provider_id}>
                  <th scope="row">{provider.name}</th>
                  <td className="num">{provider.throughput?.completed_calls_in_window ?? "—"}</td>
                  <td className="num">{provider.throughput?.terminal_calls_in_window ?? "—"}</td>
                  <td className="num">{formatWindowSeconds(provider.throughput?.window_seconds)}</td>
                  <td className="num">{formatMetric(provider.throughput?.completed_calls_per_second, 2)}</td>
                  <td className="num">{formatMetric(provider.throughput?.terminal_calls_per_second, 2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="small muted" style={{ marginTop: 10, marginBottom: 0 }}>
          The window runs from the provider's earliest recorded start to latest recorded finish among completed or
          failed calls that have both timestamps. Throughput includes this run's concurrency, retries, pause gaps and
          scheduling overhead. It is not an intrinsic provider limit. Unknown timing is shown as —, not zero.
        </p>
      </section>
      <section className="panel" aria-labelledby="reliability-heading">
        <SectionHeader title="Reliability and retry observations" note="Per provider; failed calls remain visible" />
        <span className="sr-only" id="reliability-heading">
          Reliability and retry observations
        </span>
        <div className="table-wrap">
          <table className="data-table">
            <caption className="sr-only">Provider reliability and latency statistics</caption>
            <thead>
              <tr>
                <th scope="col">Provider</th>
                <th scope="col" className="num">Attempted</th>
                <th scope="col" className="num">Completed</th>
                <th scope="col" className="num">Failed</th>
                <th scope="col" className="num">Error rate</th>
                <th scope="col" className="num">p50</th>
                <th scope="col" className="num">p95</th>
                <th scope="col" className="num">Mean</th>
                <th scope="col" className="num">Retries</th>
                <th scope="col" className="num">Throttled</th>
              </tr>
            </thead>
            <tbody>
              {detail.providers.map((provider) => (
                <tr key={provider.provider_id}>
                  <th scope="row">{provider.name}</th>
                  <td className="num">{provider.queries_attempted}</td>
                  <td className="num">{provider.queries_completed}</td>
                  <td className="num">{provider.queries_failed}</td>
                  <td className="num">{formatPercent(provider.error_rate)}</td>
                  <td className="num">{formatMs(provider.latency.p50_ms)}</td>
                  <td className="num">{formatMs(provider.latency.p95_ms)}</td>
                  <td className="num">{formatMs(provider.latency.mean_ms)}</td>
                  <td className="num">{provider.cost.retry_count}</td>
                  <td className="num">{provider.cost.throttled_count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="small muted" style={{ marginTop: 10, marginBottom: 0 }}>
          Latency is client wall time across completed calls, including adapter overhead and retries. It is not server
          latency or time to first token. p50/p95 use linear interpolation over observed calls. Error rate is failed
          calls divided by attempted calls; zero attempted queries yields an unknown rate, not 0%.
        </p>
      </section>
      <section className="panel" aria-labelledby="failure-breakdown-heading">
        <SectionHeader
          title="Failure breakdown"
          note="Failed calls grouped by safe diagnostic fields; messages remain in the Query explorer"
        />
        <span className="sr-only" id="failure-breakdown-heading">
          Failure breakdown
        </span>
        {detail.providers.some((provider) => (provider.failure_breakdown?.failed_calls ?? 0) > 0) ? (
          <div className="table-wrap">
            <table className="data-table">
              <caption className="sr-only">Failed-call categories by provider</caption>
              <thead>
                <tr>
                  <th scope="col">Provider</th>
                  <th scope="col">Error code</th>
                  <th scope="col">Error class</th>
                  <th scope="col">Retryable</th>
                  <th scope="col" className="num">Failed calls</th>
                </tr>
              </thead>
              <tbody>
                {detail.providers.flatMap((provider) =>
                  (provider.failure_breakdown?.categories ?? []).map((category) => (
                    <tr key={`${provider.provider_id}-${category.code}-${category.error_class}-${String(category.retryable)}`}>
                      <th scope="row">{provider.name}</th>
                      <td>
                        <code>{category.code}</code>
                        <span className="small muted" style={{ display: "block", marginTop: 2 }}>
                          {errorRemediation(category.code)}
                        </span>
                      </td>
                      <td>{category.error_class}</td>
                      <td>{category.retryable ? "retryable" : "non-retryable"}</td>
                      <td className="num">{category.count}</td>
                    </tr>
                  )),
                )}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="small muted">No failed calls were recorded for this run.</p>
        )}
        <p className="small muted" style={{ marginTop: 10, marginBottom: 0 }}>
          Counts include failed terminal calls only and use the recorded error code, class and retryability; full messages
          and per-query context remain in the Query explorer. Blank or missing error records are shown as UNKNOWN_ERROR.
        </p>
      </section>
      <section className="panel" aria-labelledby="cost-heading">
        <SectionHeader
          title="Cost and usage observations"
          note="Measured, estimated and unknown are kept distinct; no consumption is invented"
        />
        <span className="sr-only" id="cost-heading">
          Cost and usage observations
        </span>
        <div className="table-wrap">
          <table className="data-table">
            <caption className="sr-only">Cost and usage observations by provider</caption>
            <thead>
              <tr>
                <th scope="col">Provider</th>
                <th scope="col" className="num">API calls observed</th>
                <th scope="col" className="num">Copilot Credits observed</th>
                <th scope="col" className="num">Estimated USD</th>
                <th scope="col" className="num">Measured USD</th>
                <th scope="col" className="num">Not billed USD</th>
                <th scope="col" className="num">Unknown-cost queries</th>
              </tr>
            </thead>
            <tbody>
              {detail.providers.map((provider) => {
                const cost = provider.cost;
                return (
                  <tr key={provider.provider_id}>
                    <th scope="row">{provider.name}</th>
                    <td className="num">
                      {cost.api_calls_observed === null ? "unknown" : cost.api_calls_observed}
                      {cost.api_calls_unknown_queries > 0 ? (
                        <span className="metric-ci">{cost.api_calls_unknown_queries} queries unobserved</span>
                      ) : null}
                    </td>
                    <td className="num">
                      {cost.copilot_credits_observed === null ? "not reported" : formatMetric(cost.copilot_credits_observed, 2)}
                      {cost.copilot_credits_unknown_queries > 0 && cost.copilot_credits_observed !== null ? (
                        <span className="metric-ci">{cost.copilot_credits_unknown_queries} queries unobserved</span>
                      ) : null}
                    </td>
                    <td className="num">{cost.estimated_cost_usd === null ? "—" : `$${formatMetric(cost.estimated_cost_usd, 4)}`}</td>
                    <td className="num">{cost.measured_cost_usd === null ? "—" : `$${formatMetric(cost.measured_cost_usd, 4)}`}</td>
                    <td className="num">{cost.not_billed_usd === null ? "—" : `$${formatMetric(cost.not_billed_usd, 4)}`}</td>
                    <td className="num">{cost.unknown_cost_queries}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <ul className="cost-note-list">
          {detail.providers.map((provider) => (
            <li className="cost-note" key={provider.provider_id}>
              <strong>{provider.name}.</strong> {provider.cost.billing_notes.length ? provider.cost.billing_notes.join(" ") : "No billing note was returned for completed calls."}
              {provider.cost.pricing_sources.length > 0 ? (
                <>
                  {" "}
                  {provider.cost.pricing_sources.map((source) => (
                    <a key={source} href={source} target="_blank" rel="noreferrer">
                      Pricing basis
                    </a>
                  ))}
                </>
              ) : null}
            </li>
          ))}
        </ul>
        <p className="small muted" style={{ marginTop: 10, marginBottom: 0 }}>
          “Not billed” means a local in-process reference or a documented license-covered observation; it does not prove
          an entitlement. A zero observed API-call count for a local provider is a measurement; missing provider usage
          remains unknown. Provider-side charges for failed or retried calls may not be observable here. For Copilot
          Retrieval, the pay-as-you-go preview price is an estimate only and should be confirmed against current terms.
        </p>
      </section>
    </div>
  );
}

function ThresholdSensitivityPanel({ runId }: { runId: string }) {
  const [opened, setOpened] = useState(false);
  const sensitivityQuery = useQuery({
    queryKey: ["runThresholdSensitivity", runId],
    queryFn: ({ signal }) => api.runThresholdSensitivity(runId, signal),
    enabled: Boolean(runId) && opened,
  });
  const data = sensitivityQuery.data;
  return (
    <details className="panel" onToggle={(event) => setOpened(event.currentTarget.open)}>
      <summary style={{ cursor: "pointer", fontWeight: 600 }}>Threshold sensitivity (auxiliary)</summary>
      {sensitivityQuery.isLoading && !data ? <LoadingBlock label="Computing threshold sensitivity…" /> : null}
      {sensitivityQuery.isError && !data ? (
        <InlineNotice intent="error" title="Threshold sensitivity could not be computed">
          {formatApiError(sensitivityQuery.error)}{" "}
          <Button size="small" appearance="subtle" onClick={() => void sensitivityQuery.refetch()}>
            Retry
          </Button>
        </InlineNotice>
      ) : null}
      {data ? (
        <>
          <p className="small muted">{data.caveat}</p>
          <p className="small muted">
            Method: {data.method}. Primary configured threshold: {data.primary_relevance_threshold}; k: {data.k}.
          </p>
          <div className="table-wrap">
            <table className="data-table">
              <caption className="sr-only">
                Completed-only auxiliary threshold sensitivity; not primary intent-to-treat metrics or a ranking
              </caption>
              <thead>
                <tr>
                  <th scope="col">Threshold</th>
                  <th scope="col">Provider</th>
                  <th scope="col" className="num">Completed n</th>
                  <th scope="col">Metric means with n</th>
                </tr>
              </thead>
              <tbody>
                {data.thresholds.flatMap((row) =>
                  row.providers.map((provider) => (
                    <tr key={`${row.threshold}-${provider.provider_id}`}>
                      <th scope="row">
                        {row.threshold}
                        {row.is_primary_threshold ? " (primary)" : ""}
                      </th>
                      <td>{provider.provider_id}</td>
                      <td className="num">{provider.queries_completed}</td>
                      <td>
                        {Object.entries(provider.metrics)
                          .sort(([a], [b]) => a.localeCompare(b))
                          .map(([key, value]) => `${key} ${formatMetric(value.mean)} (n=${value.n ?? "missing"})`)
                          .join("; ")}
                      </td>
                    </tr>
                  )),
                )}
              </tbody>
            </table>
          </div>
        </>
      ) : null}
    </details>
  );
}

export function RunDashboardPage() {
  const { runId = "" } = useParams();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<DashboardTab>("results");
  const [inspectedQueryId, setInspectedQueryId] = useState<string | null>(() => searchParams.get("query"));

  useEffect(() => {
    setTab("results");
  }, [runId]);

  useEffect(() => {
    setInspectedQueryId(searchParams.get("query"));
  }, [runId, searchParams]);

  function setInspection(queryId: string | null) {
    setInspectedQueryId(queryId);
    setSearchParams((current) => searchParamsWithQuery(current, queryId), { replace: true });
  }

  const runQuery = useQuery({
    queryKey: ["run", runId],
    queryFn: ({ signal }) => api.run(runId, signal),
    enabled: Boolean(runId),
    refetchInterval: (query) => {
      const data = query.state.data;
      return data && isActiveStatus(data.run.status) ? 1000 : false;
    },
  });
  const controlMutation = useMutation({
    mutationFn: (action: "pause" | "cancel" | "resume") => api.controlRun(runId, action),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["run", runId] });
      void queryClient.invalidateQueries({ queryKey: ["overview"] });
      void queryClient.invalidateQueries({ queryKey: ["runs"] });
    },
  });
  const retryMutation = useMutation({
    mutationFn: () => api.retryFailed(runId),
    onSuccess: (result) => {
      void queryClient.invalidateQueries({ queryKey: ["run", runId] });
      void queryClient.invalidateQueries({ queryKey: ["overview"] });
      void queryClient.invalidateQueries({ queryKey: ["runs"] });
      navigate(`/runs/${encodeURIComponent(result.run_id)}`);
    },
  });

  if (runQuery.isLoading && !runQuery.data) {
    return (
      <>
        <PageHeader eyebrow="Run dashboard" title="Loading benchmark run…" subtitle={runId} />
        <LoadingBlock label="Reading checkpointed run state…" />
      </>
    );
  }
  if ((runQuery.isError && !runQuery.data) || !runQuery.data) {
    return (
      <>
        <PageHeader eyebrow="Run dashboard" title="Benchmark run unavailable" subtitle={runId} />
        <ErrorBlock
          message={formatApiError(runQuery.error)}
          onRetry={() => void runQuery.refetch()}
        />
      </>
    );
  }
  const detail = runQuery.data;
  const run = detail.run;
  const status = run.status as RunStatus;
  const active = isActiveStatus(status);
  const k = run.config.k;
  const firstProvider = detail.providers[0];
  const hasCompleted = detail.totals.calls_completed > 0;
  const canCompare = detail.providers.length >= 2 && hasCompleted;
  const statusBadge = <ToneBadge tone={runStatusTone(status)} size="medium">{runStatusLabel(status)}</ToneBadge>;
  const isBusy = controlMutation.isPending || retryMutation.isPending;
  const failedQueryCount = detail.query_results.filter(hasFailedCall).length;
  const selectedQueryCount = run.config.query_ids ? new Set(run.config.query_ids).size : 0;
  const isQuerySubset = selectedQueryCount > 0 && selectedQueryCount < detail.dataset.stats.queries;

  function requestControl(action: "pause" | "cancel" | "resume") {
    controlMutation.mutate(action);
  }

  function openCompare() {
    if (!firstProvider) return;
    if (detail.providers.length >= 2 && detail.providers[1]) {
      const params = new URLSearchParams({
        leftRun: run.id,
        leftProvider: firstProvider.provider_id,
        rightRun: run.id,
        rightProvider: detail.providers[1].provider_id,
      });
      navigate(`/compare?${params.toString()}`);
    } else {
      const params = new URLSearchParams({
        rightRun: run.id,
        rightProvider: firstProvider.provider_id,
      });
      navigate(`/compare?${params.toString()}`);
    }
  }

  const progress = detail.progress;
  const inFlight = progress.active_items ?? [];
  const inspectorRevision = [
    status,
    detail.totals.calls_completed,
    detail.totals.calls_failed,
    detail.totals.calls_cancelled,
    progress.counts.pending,
    progress.counts.running,
  ].join(":");
  const activeProviderName = (providerId: string) =>
    detail.providers.find((provider) => provider.provider_id === providerId)?.name ?? providerId;

  return (
    <>
      <div className="row" style={{ marginBottom: 8 }}>
        <Button
          appearance="subtle"
          size="small"
          icon={<ArrowLeftRegular />}
          onClick={() => navigate("/runs")}
        >
          All runs
        </Button>
      </div>
      <PageHeader
        eyebrow="Run dashboard"
        title={run.name}
        subtitle={
          <>
            <code>{run.id}</code> · {detail.dataset.manifest.name} <code>{run.config.dataset_id}@{run.config.dataset_version}</code> · Top-{k} ·{" "}
            {formatDateTime(run.created_at)}
          </>
        }
        actions={
          <>
            {statusBadge}
            {status === "running" ? (
              <Button
                appearance="secondary"
                icon={<PauseRegular />}
                disabled={isBusy}
                onClick={() => requestControl("pause")}
              >
                Pause
              </Button>
            ) : null}
            {status === "paused" ? (
              <Button
                appearance="primary"
                icon={<PlayCircleRegular />}
                disabled={isBusy}
                onClick={() => requestControl("resume")}
              >
                Resume
              </Button>
            ) : null}
            {!isTerminalStatus(status) ? (
              <Button
                appearance="secondary"
                icon={<StopRegular />}
                disabled={isBusy}
                onClick={() => requestControl("cancel")}
              >
                Cancel
              </Button>
            ) : null}
            {isTerminalStatus(status) && detail.totals.calls_failed > 0 ? (
              <Button
                appearance="secondary"
                icon={<ArrowClockwiseRegular />}
                disabled={isBusy}
                onClick={() => retryMutation.mutate()}
              >
                Retry failed queries
              </Button>
            ) : null}
            <Button
              appearance="secondary"
              icon={<ArrowSwapRegular />}
              disabled={!canCompare}
              onClick={openCompare}
            >
              Compare
            </Button>
            <Button
              appearance="secondary"
              icon={<ArrowDownloadRegular />}
              onClick={() => navigate(`/reports?run=${encodeURIComponent(run.id)}`)}
            >
              Report
            </Button>
          </>
        }
      />

      <div className="stack">
        {runQuery.isError ? (
          <InlineNotice intent="warning" title="Live updates interrupted">
            The last loaded snapshot remains visible below; a background refresh failed.{" "}
            <Button size="small" appearance="subtle" onClick={() => void runQuery.refetch()}>
              Retry
            </Button>
          </InlineNotice>
        ) : null}
        {runQuery.isFetching && active ? (
          <p className="small muted" style={{ margin: 0 }} role="status">
            <ArrowClockwiseRegular aria-hidden style={{ verticalAlign: "middle", marginRight: 5 }} />
            Live updates every second while execution is active.
          </p>
        ) : null}
        {controlMutation.isError ? (
          <InlineNotice intent="error" title="Run control request was not accepted">
            {formatApiError(controlMutation.error)}
          </InlineNotice>
        ) : null}
        {retryMutation.isError ? (
          <InlineNotice intent="error" title="Retry run was not created">
            {formatApiError(retryMutation.error)}
          </InlineNotice>
        ) : null}
        {isTerminalStatus(status) && detail.totals.calls_failed > 0 ? (
          <InlineNotice intent="warning" title="Retrying failed queries creates a new run">
            {failedQueryCount} {failedQueryCount === 1 ? "query has" : "queries have"} at least one failed provider
            call. The new run uses the same config and frozen dataset snapshot and re-runs all{" "}
            {detail.providers.length} provider{detail.providers.length === 1 ? "" : "s"} for each selected query,
            including previously successful calls on those queries. The original run and its evidence remain
            unchanged.
          </InlineNotice>
        ) : null}
        {isQuerySubset ? (
          <InlineNotice intent="info" title="This run evaluates a selected query subset">
            It evaluates {selectedQueryCount} of {detail.dataset.stats.queries} dataset queries. All
            configured providers were run only on that subset; this is not a full-dataset benchmark. Comparisons
            include only completed queries shared by both sides.
          </InlineNotice>
        ) : null}
        {detail.comparability.status !== "comparable" ? (
          <InlineNotice
            intent={detail.comparability.status === "not_comparable" ? "error" : "warning"}
            title={detail.comparability.rankings_allowed ? "Limited comparability — review the checks" : "Provider rankings are withheld for this run"}
          >
            {detail.comparability.summary} Open the Results tab for the full check list and proposed remedies.
          </InlineNotice>
        ) : null}
        {status === "failed" ? (
          <InlineNotice intent="error" title="Every attempted provider call failed">
            Inspect the error codes and messages in the query explorer after checking credentials/configuration. No
            metric value has been invented for failed calls.
          </InlineNotice>
        ) : null}

        {active ? (
          <section className="panel progress-panel" aria-labelledby="progress-heading">
            <div className="progress-head">
              <div>
                <h2 className="progress-title" id="progress-heading">
                  {status === "running"
                    ? "Benchmark running"
                    : status === "paused"
                      ? "Execution paused — pending work is retained"
                      : status === "cancelling"
                        ? "Cancellation requested — finishing in-flight calls"
                        : "Benchmark queued"}
                </h2>
                <p className="progress-sub">
                  {detail.totals.provider_calls_total} query/provider pairs · {detail.dataset.manifest.synthetic ? "Synthetic dataset" : "Imported dataset"} ·{" "}
                  {detail.providers.length} providers · concurrency {run.config.concurrency}
                </p>
              </div>
              <div className="row">
                {status === "paused" ? (
                  <Button
                    appearance="primary"
                    size="small"
                    icon={<PlayCircleRegular />}
                    disabled={isBusy}
                    onClick={() => requestControl("resume")}
                  >
                    Resume
                  </Button>
                ) : null}
                {status === "running" ? (
                  <Button
                    appearance="secondary"
                    size="small"
                    icon={<PauseRegular />}
                    disabled={isBusy}
                    onClick={() => requestControl("pause")}
                  >
                    Pause
                  </Button>
                ) : null}
                {status !== "cancelling" ? (
                  <Button
                    appearance="secondary"
                    size="small"
                    icon={<StopRegular />}
                    disabled={isBusy}
                    onClick={() => requestControl("cancel")}
                  >
                    Cancel
                  </Button>
                ) : null}
              </div>
            </div>
            <ProgressBar
              value={progress.completed_fraction}
              max={1}
              thickness="large"
              aria-label={`Benchmark progress: ${Math.round(progress.completed_fraction * 100)} percent complete`}
            />
            <div className="progress-stats">
              <span>
                <strong>{Math.round(progress.completed_fraction * 100)}%</strong> of calls finished
              </span>
              <span>
                Completed <strong>{progress.counts.completed}</strong>
              </span>
              <span>
                Failed <strong>{progress.counts.failed}</strong>
              </span>
              <span>
                Running <strong>{progress.counts.running}</strong>
              </span>
              <span>
                Pending <strong>{progress.counts.pending}</strong>
              </span>
              <span>
                Elapsed{" "}
                <strong>{formatDuration(progress.elapsed_seconds)}</strong>
              </span>
              <span>
                Remaining{" "}
                <strong>
                  {progress.eta_is_estimate && progress.eta_seconds !== null
                    ? `~${formatDuration(progress.eta_seconds)} (rough estimate)`
                    : "not yet reliable"}
                </strong>
              </span>
            </div>
            {inFlight.length > 0 ? (
              <p className="small muted" style={{ margin: 0 }}>
                In flight:{" "}
                {inFlight.map((item) => `${item.query_id} → ${activeProviderName(item.provider_id)}`).join(" · ")}
                {progress.counts.running > inFlight.length ? ` · +${progress.counts.running - inFlight.length} more` : ""}
              </p>
            ) : (
              <p className="small muted" style={{ margin: 0 }}>
                No query is currently in flight. In-flight identifiers appear here while a call is running.
              </p>
            )}
            <p className="small muted" style={{ margin: 0 }}>
              Completed calls are checkpointed immediately. Pausing lets in-flight calls finish and retains pending
              work; cancelling retains completed/failed evidence and marks the run cancelled. ETA is omitted until at
              least five calls finish and is only a rough estimate.
            </p>
          </section>
        ) : null}

        {status === "completed" || status === "completed_with_errors" ? (
          <p className="small muted" style={{ margin: 0 }}>
            Finished {formatDateTime(run.finished_at)} · {formatDuration(detail.run.clock.elapsed_seconds)} elapsed ·{" "}
            {detail.totals.calls_completed} completed / {detail.totals.calls_failed} failed calls
          </p>
        ) : null}

        <div>
          <TabList
            className="dashboard-tabs"
            selectedValue={tab}
            onTabSelect={(_, data) => setTab(data.value as DashboardTab)}
            aria-label="Run dashboard sections"
          >
            <Tab value="results">Results</Tab>
            <Tab value="methods">Methods &amp; limitations</Tab>
            <Tab value="costs">Reliability &amp; cost</Tab>
          </TabList>
          <div style={{ marginTop: 14 }}>
            {tab === "results" ? <ResultsTab detail={detail} onInspect={(queryId) => setInspection(queryId)} /> : null}
            {tab === "methods" ? <MethodsTab detail={detail} /> : null}
            {tab === "costs" ? <CostsTab detail={detail} /> : null}
          </div>
        </div>
      </div>
      <QueryInspector
        runId={run.id}
        queryId={inspectedQueryId}
        k={k}
        relevanceThreshold={run.config.relevance_threshold}
        refreshToken={inspectorRevision}
        onClose={() => setInspection(null)}
      />
    </>
  );
}
