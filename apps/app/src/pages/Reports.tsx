import { Button, Tab, TabList } from "@fluentui/react-components";
import {
  ArrowDownloadRegular,
  ArrowSyncRegular,
  DocumentRegular,
  OpenRegular,
} from "@fluentui/react-icons";
import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { api, formatApiError } from "../api/client";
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
  formatDateTime,
  formatNumber,
  isTerminalStatus,
  runProgressRevision,
  runStatusLabel,
  runStatusTone,
} from "../lib/format";

const FORMAT_OPTIONS = [
  { value: "html", label: "HTML", extension: "html", mime: "text/html" },
  { value: "md", label: "Markdown", extension: "md", mime: "text/markdown" },
  { value: "json", label: "JSON", extension: "json", mime: "application/json" },
  { value: "csv", label: "CSV", extension: "csv", mime: "text/csv" },
] as const;

type ReportFormat = (typeof FORMAT_OPTIONS)[number]["value"];

export function reportDownloadFilename(runId: string, extension: string, interim = false): string {
  return `${runId}-${interim ? "interim-" : ""}report.${extension}`;
}

function downloadText(filename: string, text: string, mime: string) {
  const blob = new Blob([text], { type: `${mime};charset=utf-8` });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function ReportsPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [selectedRunId, setSelectedRunId] = useState("");
  const [format, setFormat] = useState<ReportFormat>("html");
  const [previewExpanded, setPreviewExpanded] = useState(false);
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
  const selectedRun = runs.find((run) => run.id === selectedRunId) ?? null;
  const selectedFormat = FORMAT_OPTIONS.find((option) => option.value === format) ?? FORMAT_OPTIONS[0];
  const selectedIsInterim = selectedRun ? !isTerminalStatus(selectedRun.status) : false;

  useEffect(() => {
    if (!runs.length) return;
    if (selectedRunId && runs.some((run) => run.id === selectedRunId)) return;
    const requested = searchParams.get("run");
    setSelectedRunId(runs.find((run) => run.id === requested)?.id ?? runs[0].id);
  }, [runs, searchParams, selectedRunId]);

  const reportQuery = useQuery({
    // Reports generated for an active run are progress snapshots. Re-key by
    // the run's progress so polling turns into a new report (and the download
    // stays disabled while that fresh report is generated) instead of serving
    // the earlier partial snapshot.
    queryKey: ["report", selectedRunId, format, selectedRun ? runProgressRevision(selectedRun) : ""],
    queryFn: ({ signal }) => api.reportText(selectedRunId, format, signal),
    enabled: Boolean(selectedRunId && selectedRun),
    // Reports may gain supplementary evaluation summaries after the preview was cached.
    // Always revalidate on mount so a revisit sees evaluations added via the CLI/API too.
    staleTime: 0,
    retry: false,
  });
  const previewText = reportQuery.data ?? "";
  const truncated = format !== "html" && previewText.length > 16_000;
  const preview = truncated ? `${previewText.slice(0, 16_000)}\n\n… preview truncated. Download the report for the complete file.` : previewText;

  const header = (
    <PageHeader
      eyebrow="Export and share"
      title="Reports"
      subtitle="Self-contained, script-free reports with methods, comparability checks, and limitations on the face of the evidence."
      actions={
        <Button
          appearance="secondary"
          icon={<DocumentRegular />}
          disabled={!selectedRun}
          onClick={() => {
            if (selectedRun) navigate(`/runs/${selectedRun.id}`);
          }}
        >
          Open run dashboard
        </Button>
      }
    />
  );

  if (runsQuery.isLoading) {
    return (
      <>
        {header}
        <LoadingBlock label="Loading report-ready runs…" />
      </>
    );
  }
  if (!runsQuery.data) {
    return (
      <>
        {header}
        <ErrorBlock message={formatApiError(runsQuery.error)} onRetry={() => void runsQuery.refetch()} />
      </>
    );
  }
  const runsRefreshNotice = runsQuery.isError ? (
    <InlineNotice intent="warning" title="Live runs refresh interrupted">
      Showing the last loaded report-ready runs; a background refresh failed.{" "}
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
            icon={<DocumentRegular />}
            title="No completed benchmark calls to report yet"
            action={
              <Button appearance="primary" onClick={() => navigate("/benchmarks")}>
                Build a benchmark
              </Button>
            }
          >
            Reports are generated from checkpointed run evidence. Completed calls are enough — a run does not have to
            be perfect. Failed calls stay visible as failures instead of being smoothed away.
          </EmptyBlock>
        </div>
      </>
    );
  }

  return (
    <>
      {header}
      {runsRefreshNotice}
      <div className="report-layout">
        <aside className="panel" aria-label="Report options">
          <SectionHeader title="Choose evidence" note="One frozen run snapshot per report" />
          <div className="form-field">
            <label htmlFor="report-run">Benchmark run</label>
            <select
              id="report-run"
              className="native-select"
              value={selectedRunId}
              onChange={(event) => setSelectedRunId(event.target.value)}
            >
              {runs.map((run) => (
                <option key={run.id} value={run.id}>
                  {run.name} · {formatDateTime(run.created_at)}
                </option>
              ))}
            </select>
          </div>
          {selectedRun ? (
            <div style={{ marginTop: 12 }}>
              <div className="row" style={{ marginBottom: 6 }}>
                <ToneBadge tone={runStatusTone(selectedRun.status)}>{runStatusLabel(selectedRun.status)}</ToneBadge>
                {selectedRun.synthetic ? <ToneBadge tone="warning">Synthetic dataset</ToneBadge> : null}
                {selectedIsInterim ? <ToneBadge tone="warning">Interim progress snapshot</ToneBadge> : null}
              </div>
              <p className="small muted" style={{ marginBottom: 6 }}>
                <code>{selectedRun.id}</code>
                <br />
                {selectedRun.dataset_id}@{selectedRun.dataset_version} · Top-{selectedRun.k} ·{" "}
                {selectedRun.providers.length} providers
                <br />
                {formatNumber(selectedRun.completed_items)} completed calls · {formatNumber(selectedRun.failed_items)} failed
              </p>
            </div>
          ) : null}

          <div className="form-field" style={{ marginTop: 14 }}>
            <span className="form-label">Format</span>
            <TabList
              selectedValue={format}
              onTabSelect={(_, data) => {
                setFormat(data.value as ReportFormat);
                setPreviewExpanded(false);
              }}
              aria-label="Report format"
            >
              {FORMAT_OPTIONS.map((option) => (
                <Tab key={option.value} value={option.value}>
                  {option.label}
                </Tab>
              ))}
            </TabList>
          </div>

          <div className="row" style={{ marginTop: 16 }}>
            <Button
              appearance="primary"
              icon={<ArrowDownloadRegular />}
              disabled={!selectedRun || !reportQuery.data || reportQuery.isFetching || reportQuery.isError}
              onClick={() => {
                if (selectedRun && reportQuery.data) {
                  downloadText(
                    reportDownloadFilename(selectedRun.id, selectedFormat.extension, selectedIsInterim),
                    reportQuery.data,
                    selectedFormat.mime,
                  );
                }
              }}
            >
              Download {selectedFormat.label}
            </Button>
            <Button
              appearance="secondary"
              icon={<OpenRegular />}
              disabled={!reportQuery.data || reportQuery.isFetching || reportQuery.isError}
              onClick={() => {
                if (!reportQuery.data) return;
                const blob = new Blob([reportQuery.data], {
                  type: `${selectedFormat.mime};charset=utf-8`,
                });
                const url = URL.createObjectURL(blob);
                window.open(url, "_blank", "noopener,noreferrer");
                window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
              }}
            >
              Open in tab
            </Button>
          </div>

          <div style={{ marginTop: 16 }}>
            <InlineNotice intent="info" title="Safe by default">
              Reports contain no raw provider responses, credentials, tokens, or remote assets. HTML is self-contained
              and script-free. Raw payloads remain available only in the local Query Inspector.
            </InlineNotice>
          </div>

          {selectedRun && selectedIsInterim ? (
            <div style={{ marginTop: 16 }}>
              <InlineNotice intent="warning" title="Interim progress snapshot">
                This report covers {formatNumber(selectedRun.completed_items)} completed and{" "}
                {formatNumber(selectedRun.failed_items)} failed calls so far. It can change while the run continues and
                is not final evidence; its download filename includes “interim”.
              </InlineNotice>
            </div>
          ) : null}

          <div style={{ marginTop: 14 }}>
            <div className="form-label" style={{ marginBottom: 5 }}>
              What reports include
            </div>
            <ul className="small" style={{ margin: 0, paddingLeft: 18 }}>
              <li>Executive summary and explicit comparability verdict</li>
              <li>Metric definitions, valid n, bootstrap intervals, and sample size</li>
              <li>Per-provider configurations, reliability and cost observations</li>
              <li>Synthetic / fixture warnings and interpretation limitations</li>
              <li>Per-query metric values with failure states preserved</li>
              <li>Stored answer and judge evaluation summaries as a separate supplement (HTML, Markdown and JSON only)</li>
              <li>Reproducibility checksum, seed, environment, and JSON export</li>
            </ul>
          </div>
        </aside>

        <section className="report-preview-wrap" aria-labelledby="report-preview-heading">
          <div className="panel">
            <div className="report-toolbar">
              <div>
                <h2 className="report-toolbar-title" id="report-preview-heading">
                  {selectedFormat.label} report preview
                </h2>
                <p className="small muted" style={{ margin: "2px 0 0" }}>
                  {selectedRun
                    ? `${selectedIsInterim ? "Interim progress snapshot · " : ""}${selectedRun.name} · ${selectedFormat.extension.toUpperCase()} generated locally`
                    : ""}
                </p>
              </div>
              <div className="row">
                {format === "html" ? (
                  <Button appearance="subtle" size="small" onClick={() => setPreviewExpanded((value) => !value)}>
                    {previewExpanded ? "Use compact preview" : "Expand preview"}
                  </Button>
                ) : null}
                <Button
                  appearance="subtle"
                  size="small"
                  icon={<ArrowSyncRegular />}
                  disabled={!selectedRun || reportQuery.isFetching}
                  onClick={() => void reportQuery.refetch()}
                >
                  {reportQuery.isFetching ? "Refreshing report…" : "Refresh report"}
                </Button>
              </div>
            </div>
            {reportQuery.isError && reportQuery.data ? (
              <InlineNotice intent="warning" title="Report refresh interrupted">
                Showing the last loaded report preview; downloads remain disabled until a refresh succeeds.{" "}
                <Button size="small" appearance="subtle" onClick={() => void reportQuery.refetch()}>
                  Retry
                </Button>
                <span className="small" style={{ display: "block", marginTop: 4 }}>
                  {formatApiError(reportQuery.error)}
                </span>
              </InlineNotice>
            ) : null}
            {reportQuery.isLoading ? (
              <LoadingBlock label={`Generating ${selectedFormat.label} report locally…`} />
            ) : reportQuery.isError && !reportQuery.data ? (
              <ErrorBlock
                message={formatApiError(reportQuery.error)}
                onRetry={() => void reportQuery.refetch()}
              />
            ) : !selectedRun ? (
              <EmptyBlock title="Select a run to generate a report" />
            ) : format === "html" ? (
              <iframe
                title={`${selectedRun.name} HTML benchmark report`}
                className="report-preview-frame"
                srcDoc={previewText}
                sandbox=""
                style={previewExpanded ? { height: "84vh" } : undefined}
              />
            ) : (
              <pre className="report-preview-pre" tabIndex={0} aria-label={`${selectedFormat.label} report text preview`}>
                {preview}
              </pre>
            )}
            <p className="small muted" style={{ marginTop: 10, marginBottom: 0 }}>
              Preview is generated on demand by the local engine. Download or open in a new tab for the complete file.
              Reports deliberately omit raw responses and are not an upload or sharing feature.
            </p>
          </div>
        </section>
      </div>
    </>
  );
}
