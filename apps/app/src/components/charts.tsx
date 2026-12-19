import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { formatDateShort, formatMetric, formatMs, providerColor } from "../lib/format";

const axisTick = { fill: "var(--colorNeutralForeground3)", fontSize: 11 };
const tooltipStyle = {
  background: "var(--colorNeutralBackground1)",
  border: "1px solid var(--colorNeutralStroke1)",
  borderRadius: 6,
  color: "var(--colorNeutralForeground1)",
  fontSize: 12,
};

interface ProviderValue {
  name: string;
  value: number | null;
  ciLow?: number | null;
  ciHigh?: number | null;
  validN?: number;
  missing?: number;
  ittMean?: number | null;
  ittN?: number;
  failedPenalized?: number;
  ineligibleFailed?: number;
}

function ChartDataTable({
  caption,
  rows,
  columns,
}: {
  caption: string;
  rows: Array<Array<string | number>>;
  columns: string[];
}) {
  return (
    <details className="chart-data">
      <summary>View data table</summary>
      <div className="chart-data-wrap">
        <table className="chart-table">
          <caption>{caption}</caption>
          <thead>
            <tr>
              {columns.map((column) => (
                <th scope="col" key={column}>
                  {column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, index) => (
              <tr key={index}>
                {row.map((cell, cellIndex) => (
                  <td key={cellIndex}>{cell}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}

export function ProviderMetricChart({
  title,
  description,
  data,
  unit = "0–1",
  higherIsBetter = true,
  n,
}: {
  title: string;
  description: string;
  data: ProviderValue[];
  unit?: string;
  higherIsBetter?: boolean;
  n?: number;
}) {
  const hasValues = data.some((item) => item.value !== null);
  const rows = data.map((item) => [
    item.name,
    formatMetric(item.value),
    item.ciLow === null || item.ciLow === undefined || item.ciHigh === null || item.ciHigh === undefined
      ? "—"
      : `${formatMetric(item.ciLow)}–${formatMetric(item.ciHigh)}`,
    item.validN === undefined ? "—" : String(item.validN),
    item.missing === undefined ? "—" : String(item.missing),
    item.failedPenalized
      ? `${formatMetric(item.ittMean)} (n=${item.ittN ?? "—"}${item.ineligibleFailed ? `, ${item.ineligibleFailed} ineligible` : ""})`
      : "—",
  ]);
  return (
    <figure className="chart-frame">
      <figcaption>
        <div className="chart-title">{title}</div>
        <p className="chart-desc">{description}</p>
      </figcaption>
      {hasValues ? (
        <div className="chart-canvas" aria-label={`${title}. ${description} Exact values are in the data table.`}>
          <ResponsiveContainer width="100%" height={Math.max(170, data.length * 42 + 48)}>
            <BarChart
              data={data}
              layout="vertical"
              margin={{ top: 4, right: 44, left: 6, bottom: 4 }}
              accessibilityLayer
            >
              <CartesianGrid stroke="var(--colorNeutralStroke3)" horizontal={false} />
              <XAxis
                type="number"
                domain={[0, 1]}
                ticks={[0, 0.25, 0.5, 0.75, 1]}
                tickFormatter={(value) => formatMetric(Number(value), 2)}
                tick={axisTick}
                axisLine={{ stroke: "var(--colorNeutralStroke2)" }}
                tickLine={false}
              />
              <YAxis
                type="category"
                dataKey="name"
                width={148}
                tick={axisTick}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                cursor={{ fill: "var(--colorSubtleBackgroundHover)" }}
                contentStyle={tooltipStyle}
                formatter={(value) => [formatMetric(Number(value)), higherIsBetter ? "Higher is better" : "Lower is better"]}
              />
              <Bar dataKey="value" name={title} isAnimationActive={false} radius={[0, 3, 3, 0]} maxBarSize={22}>
                {data.map((item, index) => (
                  <Cell key={item.name} fill={providerColor(index)} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <div className="chart-empty">No completed query produced a defined value for this metric.</div>
      )}
      <div className="chart-meta">
        <span>Unit: {unit}</span>
        <span>{n === undefined ? "Valid n and missing counts are in the data table" : `Queries: n=${n}`}</span>
        <span>Headline macro mean over completed queries; ITT mean is failure-penalized and separately labelled.</span>
      </div>
      <ChartDataTable
        caption={`${title}. Values and confidence intervals.`}
        columns={["Provider", "Value", "95% CI", "Valid n", "Missing", "ITT mean"]}
        rows={rows}
      />
    </figure>
  );
}

export function buildLatencyChartData(
  data: Array<{ name: string; p50_ms: number | null; p95_ms: number | null }>,
): Array<{ name: string; p50_ms: number | null; p95_ms: number | null }> {
  // Keep missing percentiles null: coercing them to 0 would draw a zero-ms bar
  // and misrepresent "not observed" as the fastest possible latency.
  return data.map((item) => ({ name: item.name, p50_ms: item.p50_ms, p95_ms: item.p95_ms }));
}

export function ProviderLatencyChart({
  data,
}: {
  data: Array<{ name: string; p50_ms: number | null; p95_ms: number | null }>;
}) {
  const hasValues = data.some((item) => item.p50_ms !== null || item.p95_ms !== null);
  const chartData = buildLatencyChartData(data);
  return (
    <figure className="chart-frame">
      <figcaption>
        <div className="chart-title">Client call latency by provider</div>
        <p className="chart-desc">
          End-to-end local wall time for provider calls, including adapter overhead and retries. Not server-side latency.
        </p>
      </figcaption>
      {hasValues ? (
        <div className="chart-canvas" aria-label="Grouped bars of p50 and p95 client call latency in milliseconds. Exact values are in the data table.">
          <ResponsiveContainer width="100%" height={280}>
            <BarChart
              data={chartData}
              accessibilityLayer
              margin={{ top: 6, right: 12, left: 0, bottom: 28 }}
            >
              <CartesianGrid stroke="var(--colorNeutralStroke3)" vertical={false} />
              <XAxis dataKey="name" tick={axisTick} interval={0} angle={-14} textAnchor="end" height={64} axisLine={false} tickLine={false} />
              <YAxis
                tick={axisTick}
                tickFormatter={(value) => formatMs(Number(value))}
                axisLine={false}
                tickLine={false}
                width={72}
              />
              <Tooltip contentStyle={tooltipStyle} formatter={(value) => formatMs(Number(value))} />
              <Legend wrapperStyle={{ fontSize: 12, color: "var(--colorNeutralForeground2)" }} />
              <Bar dataKey="p50_ms" name="p50" fill="var(--colorBrandForeground1)" radius={[3, 3, 0, 0]} isAnimationActive={false} />
              <Bar dataKey="p95_ms" name="p95" fill="var(--colorPaletteTealForeground2)" radius={[3, 3, 0, 0]} isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <div className="chart-empty">Latency values are not available until at least one query completes.</div>
      )}
      <div className="chart-meta">
        <span>Unit: milliseconds (formatted as seconds above 1,000 ms)</span>
        <span>p50 and p95 use linear interpolation over observed completed calls.</span>
      </div>
      <ChartDataTable
        caption="Latency percentiles per provider."
        columns={["Provider", "p50", "p95"]}
        rows={data.map((item) => [item.name, formatMs(item.p50_ms), formatMs(item.p95_ms)])}
      />
    </figure>
  );
}

export interface TrendPoint {
  run_id: string;
  run_name: string;
  created_at: string;
  provider_id?: string;
  provider_key?: string;
  execution_mode?: string;
  k?: number;
  dataset_id?: string;
  dataset_version?: string;
  dataset_sha256?: string;
  synthetic?: boolean | null;
  queries_completed?: number;
  queries_attempted?: number;
  queries_failed?: number;
  provider_name: string;
  value: number | null;
}

export interface TrendSeries {
  /** Safe synthetic dataKey so provider names never collide with Recharts paths. */
  key: string;
  /** Stable identity: provider id/key + execution mode + top-K. */
  id: string;
  label: string;
  colorIndex: number;
}

export interface TrendChartModel {
  rows: Array<Record<string, string | number | null>>;
  series: TrendSeries[];
}

function trendSeriesIdentity(point: TrendPoint): string {
  return [
    point.provider_id ?? point.provider_name,
    point.provider_key ?? "",
    point.execution_mode ?? "",
    point.k ?? "",
    point.dataset_id ?? "",
    point.dataset_version ?? "",
    point.dataset_sha256 ?? "",
    point.synthetic === null || point.synthetic === undefined ? "" : String(point.synthetic),
    point.queries_completed ?? "",
    point.queries_attempted ?? "",
  ].join("|");
}

/**
 * Group per-run trend points into one line per provider identity, execution
 * mode, and top-K. A run at K=5 and a run at K=10 are different measurements
 * and must never be connected as a single trend line, and live vs fixture (or
 * other same-named) providers must not collapse into one series.
 */
export function buildTrendChart(points: TrendPoint[]): TrendChartModel {
  const runMap = new Map<string, { run_id: string; created_at: string; run_name: string }>();
  for (const point of points) runMap.set(point.run_id, point);
  const runs = [...runMap.values()].sort(
    (a, b) => a.created_at.localeCompare(b.created_at) || a.run_id.localeCompare(b.run_id),
  );

  const contextLabels = new Set(
    points.map(
      (point) =>
        `${point.dataset_id ?? ""}@${point.dataset_version ?? ""}|${point.dataset_sha256 ?? ""}|${String(point.synthetic ?? "")}`,
    ),
  );
  const sampleLabels = new Set(
    points.map((point) => `${point.queries_completed ?? ""}/${point.queries_attempted ?? ""}`),
  );
  const entries = new Map<
    string,
    { id: string; baseLabel: string; provider_id?: string; provider_name: string }
  >();
  for (const point of points) {
    const id = trendSeriesIdentity(point);
    if (entries.has(id)) continue;
    const mode = point.execution_mode && point.execution_mode !== "live" ? ` (${point.execution_mode})` : "";
    const topK = point.k !== undefined && point.k !== null ? ` · k=${point.k}` : "";
    const context =
      contextLabels.size > 1 && point.dataset_id
        ? ` · ${point.dataset_id}@${point.dataset_version ?? "?"}`
        : "";
    const synthetic = point.synthetic === true ? " · synthetic" : "";
    const sample =
      sampleLabels.size > 1 &&
      point.queries_completed !== undefined &&
      point.queries_attempted !== undefined
        ? ` · n=${point.queries_completed}/${point.queries_attempted}`
        : "";
    entries.set(id, {
      id,
      baseLabel: `${point.provider_name}${mode}${topK}${synthetic}${context}${sample}`,
      provider_id: point.provider_id,
      provider_name: point.provider_name,
    });
  }
  const labelCounts = new Map<string, number>();
  for (const entry of entries.values()) {
    labelCounts.set(entry.baseLabel, (labelCounts.get(entry.baseLabel) ?? 0) + 1);
  }
  const orderedEntries = [...entries.values()];
  const series: TrendSeries[] = orderedEntries.map((entry, index) => ({
    key: `series_${index}`,
    id: entry.id,
    label:
      (labelCounts.get(entry.baseLabel) ?? 0) > 1
        ? `${entry.baseLabel} · ${entry.provider_id ?? entry.id}`
        : entry.baseLabel,
    colorIndex: index,
  }));
  const seriesById = new Map(orderedEntries.map((entry, index) => [entry.id, series[index]]));

  const rows = runs.map((run) => {
    const runPoint = points.find((point) => point.run_id === run.run_id);
    const sampleNote =
      runPoint?.queries_attempted !== undefined && runPoint.queries_completed !== undefined
        ? ` · ${runPoint.queries_completed}/${runPoint.queries_attempted} completed${
            runPoint.queries_failed ? `, ${runPoint.queries_failed} failed` : ""
          }`
        : "";
    const row: Record<string, string | number | null> = {
      label: `${formatDateShort(run.created_at)} · ${run.run_name.length > 20 ? `${run.run_name.slice(0, 19)}…` : run.run_name}${sampleNote}`,
      run_id: run.run_id,
    };
    for (const item of series) row[item.key] = null;
    for (const point of points) {
      if (point.run_id !== run.run_id) continue;
      const target = seriesById.get(trendSeriesIdentity(point));
      if (target) row[target.key] = point.value;
    }
    return row;
  });
  return { rows, series };
}

export function MetricTrendChart({
  title,
  description,
  points,
  n,
}: {
  title: string;
  description: string;
  points: TrendPoint[];
  n?: number;
}) {
  const { rows: chartData, series } = buildTrendChart(points);
  const hasValues = points.some((point) => point.value !== null);
  return (
    <figure className="chart-frame">
      <figcaption>
        <div className="chart-title">{title}</div>
        <p className="chart-desc">{description}</p>
      </figcaption>
      {hasValues && chartData.length > 0 ? (
        <div className="chart-canvas" aria-label={`${title}. ${description} Exact values are in the data table.`}>
          <ResponsiveContainer width="100%" height={280}>
            <LineChart data={chartData} accessibilityLayer margin={{ top: 8, right: 20, left: 0, bottom: 44 }}>
              <CartesianGrid stroke="var(--colorNeutralStroke3)" vertical={false} />
              <XAxis
                dataKey="label"
                tick={axisTick}
                interval={0}
                angle={-14}
                textAnchor="end"
                height={72}
                axisLine={false}
                tickLine={false}
              />
              <YAxis
                domain={[0, 1]}
                ticks={[0, 0.25, 0.5, 0.75, 1]}
                tickFormatter={(value) => formatMetric(Number(value), 2)}
                tick={axisTick}
                axisLine={false}
                tickLine={false}
                width={42}
              />
              <Tooltip contentStyle={tooltipStyle} formatter={(value) => formatMetric(Number(value))} labelStyle={{ fontWeight: 600 }} />
              <Legend wrapperStyle={{ fontSize: 12, color: "var(--colorNeutralForeground2)" }} />
              {series.map((item) => (
                <Line
                  key={item.key}
                  type="monotone"
                  dataKey={item.key}
                  name={item.label}
                  stroke={providerColor(item.colorIndex)}
                  strokeWidth={2}
                  dot={{ r: 2.5 }}
                  activeDot={{ r: 4 }}
                  connectNulls={false}
                  isAnimationActive={false}
                />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <div className="chart-empty">Run at least one benchmark to start a quality trend.</div>
      )}
      <div className="chart-meta">
        <span>Unit: 0–1</span>
        {n !== undefined ? <span>Queries per run: n={n}</span> : null}
        <span>Each point is a macro mean over that run&apos;s completed queries. Synthetic and fixture runs are labelled elsewhere and are not live vendor evidence.</span>
      </div>
      <ChartDataTable
        caption={`${title}. Points are per run and provider.`}
        columns={["Run", ...series.map((item) => item.label)]}
        rows={chartData.map((row) => [String(row.label), ...series.map((item) => formatMetric(row[item.key] as number | null))])}
      />
    </figure>
  );
}

export function PerformanceTrendChart({
  title,
  description,
  points,
  formatValue = formatMs,
  unitLabel = "Unit: milliseconds (formatted as seconds above 1,000 ms)",
  valueDescription = "p95 client call latency per run; lower is better. Not provider server latency.",
  emptyMessage = "Run at least one benchmark to start a latency trend.",
  dataCaption,
}: {
  title: string;
  description: string;
  points: TrendPoint[];
  formatValue?: (value: number | null) => string;
  unitLabel?: string;
  valueDescription?: string;
  emptyMessage?: string;
  dataCaption?: string;
}) {
  const { rows: chartData, series } = buildTrendChart(points);
  const hasValues = points.some((point) => point.value !== null);
  return (
    <figure className="chart-frame">
      <figcaption>
        <div className="chart-title">{title}</div>
        <p className="chart-desc">{description}</p>
      </figcaption>
      {hasValues && chartData.length > 0 ? (
        <div className="chart-canvas" aria-label={`${title}. ${description} Exact values are in the data table.`}>
          <ResponsiveContainer width="100%" height={280}>
            <LineChart data={chartData} accessibilityLayer margin={{ top: 8, right: 20, left: 4, bottom: 44 }}>
              <CartesianGrid stroke="var(--colorNeutralStroke3)" vertical={false} />
              <XAxis
                dataKey="label"
                tick={axisTick}
                interval={0}
                angle={-14}
                textAnchor="end"
                height={72}
                axisLine={false}
                tickLine={false}
              />
              <YAxis
                tickFormatter={(value) => formatValue(Number(value))}
                tick={axisTick}
                axisLine={false}
                tickLine={false}
                width={68}
              />
              <Tooltip contentStyle={tooltipStyle} formatter={(value) => formatValue(Number(value))} labelStyle={{ fontWeight: 600 }} />
              <Legend wrapperStyle={{ fontSize: 12, color: "var(--colorNeutralForeground2)" }} />
              {series.map((item) => (
                <Line
                  key={item.key}
                  type="monotone"
                  dataKey={item.key}
                  name={item.label}
                  stroke={providerColor(item.colorIndex)}
                  strokeWidth={2}
                  dot={{ r: 2.5 }}
                  activeDot={{ r: 4 }}
                  connectNulls={false}
                  isAnimationActive={false}
                />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <div className="chart-empty">{emptyMessage}</div>
      )}
      <div className="chart-meta">
        <span>{unitLabel}</span>
        <span>{valueDescription}</span>
      </div>
      <ChartDataTable
        caption={dataCaption ?? `${title}. p95 client call latency per run and provider.`}
        columns={["Run", ...series.map((item) => item.label)]}
        rows={chartData.map((row) => [String(row.label), ...series.map((item) => formatValue(row[item.key] as number | null))])}
      />
    </figure>
  );
}
