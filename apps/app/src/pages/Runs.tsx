import { Button, Input, ProgressBar } from "@fluentui/react-components";
import {
  ArrowRightRegular,
  HistoryRegular,
  PlayCircleRegular,
  SearchRegular,
} from "@fluentui/react-icons";
import { useInfiniteQuery } from "@tanstack/react-query";
import { useDeferredValue, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, formatApiError } from "../api/client";
import {
  EmptyBlock,
  ErrorBlock,
  InlineNotice,
  LoadingBlock,
  PageHeader,
  ToneBadge,
} from "../components/ui";
import {
  formatDateTime,
  formatDuration,
  formatMs,
  isActiveStatus,
  runStatusLabel,
  runStatusTone,
} from "../lib/format";

export function RunsPage() {
  const navigate = useNavigate();
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const deferredSearch = useDeferredValue(search);
  const runsQuery = useInfiniteQuery({
    queryKey: ["runs", deferredSearch],
    queryFn: ({ signal, pageParam }) =>
      api.runs(signal, { limit: 50, q: deferredSearch.trim() || undefined, cursor: pageParam }),
    initialPageParam: null as string | null,
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
    refetchInterval: (query) => {
      const loadedRuns = query.state.data?.pages.flatMap((page) => page.runs) ?? [];
      if (loadedRuns.some((run) => run.status === "pending" || run.status === "running" || run.status === "cancelling")) {
        return 1500;
      }
      // Paused work does not advance without an operator; stop the fast active
      // poll loop and check infrequently instead.
      if (loadedRuns.some((run) => run.status === "paused")) return 30_000;
      return 15_000;
    },
  });
  const runs = useMemo(
    () => runsQuery.data?.pages.flatMap((page) => page.runs) ?? [],
    [runsQuery.data],
  );
  const statuses = useMemo(() => [...new Set(runs.map((run) => run.status))].sort(), [runs]);
  const filtered = useMemo(() => {
    const needle = deferredSearch.trim().toLowerCase();
    return runs.filter((run) => {
      const matchesSearch =
        !needle ||
        `${run.id} ${run.name} ${run.dataset_id} ${run.dataset_version} ${run.providers
          .map((provider) => provider.name)
          .join(" ")}`
          .toLowerCase()
          .includes(needle);
      const matchesStatus = statusFilter === "all" || run.status === statusFilter;
      return matchesSearch && matchesStatus;
    });
  }, [deferredSearch, runs, statusFilter]);

  const header = (
    <PageHeader
      eyebrow="Executions"
      title="Runs"
      subtitle="Every benchmark is a checkpointed, reproducible snapshot. Paused and failed calls remain visible instead of disappearing."
      actions={
        <Button appearance="primary" icon={<PlayCircleRegular />} onClick={() => navigate("/benchmarks")}>
          New benchmark
        </Button>
      }
    />
  );
  if (runsQuery.isLoading) {
    return (
      <>
        {header}
        <LoadingBlock label="Loading local benchmark runs…" />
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
  const refreshNotice = runsQuery.isError ? (
    <InlineNotice intent="warning" title="Live runs refresh interrupted">
      Showing the last loaded runs; a background refresh failed.{" "}
      <Button size="small" appearance="subtle" onClick={() => void runsQuery.refetch()}>
        Retry
      </Button>
    </InlineNotice>
  ) : null;
  return (
    <>
      {header}
      <div className="stack">
        {refreshNotice}
        {runs.length === 0 ? (
          <div className="panel">
            <EmptyBlock
              icon={<HistoryRegular />}
              title="No benchmark runs yet"
              action={
                <Button appearance="primary" icon={<PlayCircleRegular />} onClick={() => navigate("/benchmarks")}>
                  Build the first benchmark
                </Button>
              }
            >
              A run freezes one dataset snapshot with one K and every selected provider. Completed calls are durable
              immediately, so pausing, cancelling, or closing the app never discards finished evidence.
            </EmptyBlock>
          </div>
        ) : (
          <section className="panel panel-flush" aria-labelledby="runs-table-heading">
            <div style={{ padding: "16px 18px 0" }}>
              <div className="table-toolbar">
                <div className="table-toolbar-group">
                  <Input
                    value={search}
                    onChange={(_, data) => setSearch(data.value)}
                    placeholder="Filter runs by name, id, dataset, provider…"
                    aria-label="Filter runs"
                    contentBefore={<SearchRegular />}
                  />
                  <select
                    className="native-select"
                    aria-label="Filter runs by status"
                    value={statusFilter}
                    onChange={(event) => setStatusFilter(event.target.value)}
                  >
                    <option value="all">All statuses</option>
                    {statuses.map((status) => (
                      <option key={status} value={status}>
                        {runStatusLabel(status as any)}
                      </option>
                    ))}
                  </select>
                </div>
                <span className="table-count">
                  Loaded {runs.length} runs · active runs refresh automatically · paused runs poll slowly
                </span>
              </div>
              <span className="sr-only" id="runs-table-heading">
                Benchmark run history
              </span>
            </div>
            {filtered.length === 0 ? (
              <EmptyBlock title="No run matches these filters">
                Clear the search text or choose another status.
              </EmptyBlock>
            ) : (
              <div className="table-wrap" style={{ borderLeft: 0, borderRight: 0, borderBottom: 0, borderRadius: 0 }}>
                <table className="data-table">
                  <caption className="sr-only">Benchmark runs</caption>
                  <thead>
                    <tr>
                      <th scope="col">Run</th>
                      <th scope="col">Status</th>
                      <th scope="col">Dataset</th>
                      <th scope="col">Providers</th>
                      <th scope="col" className="num">
                        Top-K
                      </th>
                      <th scope="col" style={{ minWidth: 170 }}>
                        Progress
                      </th>
                      <th scope="col">Created</th>
                      <th scope="col" className="shrink">
                        <span className="sr-only">Open</span>
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {filtered.map((run) => {
                      const finished = run.completed_items + run.failed_items;
                      const fraction = run.total_items ? finished / run.total_items : 0;
                      const selectedQueryCount = run.selected_query_count ?? 0;
                      return (
                        <tr key={run.id}>
                          <td>
                            <Link to={`/runs/${run.id}`} className="recent-run-link">
                              {run.name}
                            </Link>
                            <span className="query-id">{run.id}</span>
                          </td>
                          <td>
                            <ToneBadge tone={runStatusTone(run.status)}>{runStatusLabel(run.status)}</ToneBadge>
                          </td>
                          <td>
                            <span>
                              {run.dataset_id}@{run.dataset_version}
                            </span>
                            <div className="row-tags">
                              {run.synthetic ? (
                                <ToneBadge tone="warning">Synthetic</ToneBadge>
                              ) : run.synthetic === false ? (
                                <ToneBadge tone="neutral">User-supplied · not synthetic</ToneBadge>
                              ) : null}
                              {selectedQueryCount ? (
                                <ToneBadge tone="warning">
                                  Query selection · {selectedQueryCount} quer{selectedQueryCount === 1 ? "y" : "ies"}
                                </ToneBadge>
                              ) : null}
                            </div>
                          </td>
                          <td>
                            {run.providers.map((provider) => (
                              <div key={provider.id} className="small">
                                {provider.name}
                                <span className="metric-ci">{provider.id}</span>
                              </div>
                            ))}
                          </td>
                          <td className="num">{run.k}</td>
                          <td>
                            <ProgressBar value={fraction} max={1} thickness="medium" aria-label={`${Math.round(fraction * 100)} percent of calls finished`} />
                            <span className="metric-ci">
                              {finished}/{run.total_items} finished · {run.completed_items} completed · {run.failed_items} failed
                            </span>
                          </td>
                          <td>
                            {formatDateTime(run.created_at)}
                            <span className="metric-ci">
                              {run.status === "completed" || run.status === "completed_with_errors"
                                ? `Wall time ${formatDuration(
                                    run.started_at && run.finished_at
                                      ? (new Date(run.finished_at).getTime() - new Date(run.started_at).getTime()) / 1000
                                      : null,
                                  )}`
                                : `Mean call ${formatMs(run.mean_latency_ms)}`}
                            </span>
                          </td>
                          <td className="shrink">
                            <Button
                              appearance="subtle"
                              size="small"
                              icon={<ArrowRightRegular />}
                              iconPosition="after"
                              onClick={() => navigate(`/runs/${run.id}`)}
                              aria-label={`Open run ${run.name}`}
                            >
                              Open
                            </Button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
            {runsQuery.hasNextPage ? (
              <div style={{ padding: "12px 18px 16px" }}>
                <Button
                  size="small"
                  onClick={() => void runsQuery.fetchNextPage()}
                  disabled={runsQuery.isFetchingNextPage}
                >
                  {runsQuery.isFetchingNextPage ? "Loading older runs…" : "Load older runs"}
                </Button>
              </div>
            ) : null}
          </section>
        )}
      </div>
    </>
  );
}
