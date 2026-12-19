import { Button } from "@fluentui/react-components";
import { DataBarVerticalRegular, PlayCircleRegular } from "@fluentui/react-icons";
import { useQuery } from "@tanstack/react-query";
import { Navigate, useNavigate } from "react-router-dom";
import { api, formatApiError } from "../api/client";
import {
  EmptyBlock,
  ErrorBlock,
  InlineNotice,
  LoadingBlock,
  PageHeader,
} from "../components/ui";

export function ResultsRedirect() {
  const navigate = useNavigate();
  const runsQuery = useQuery({
    queryKey: ["runs"],
    queryFn: ({ signal }) => api.runs(signal),
  });
  const header = (
    <PageHeader
      eyebrow="Results dashboard"
      title="Results"
      subtitle="The latest completed benchmark, or a clear path to create one if no evidence exists yet."
    />
  );
  if (runsQuery.isLoading) {
    return (
      <>
        {header}
        <LoadingBlock label="Finding the latest completed results…" />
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
    <InlineNotice intent="warning" title="Results runs refresh interrupted">
      Showing the last loaded results lookup; a background refresh failed.{" "}
      <Button size="small" appearance="subtle" onClick={() => void runsQuery.refetch()}>
        Retry
      </Button>
    </InlineNotice>
  ) : null;
  const latest = [...(runsQuery.data?.runs ?? [])]
    .filter(
      (run) =>
        (run.status === "completed" || run.status === "completed_with_errors") && run.completed_items > 0,
    )
    .sort((left, right) => {
      const leftTime = Date.parse(left.finished_at ?? left.updated_at ?? left.created_at);
      const rightTime = Date.parse(right.finished_at ?? right.updated_at ?? right.created_at);
      const timeOrder = (Number.isFinite(rightTime) ? rightTime : -Infinity) -
        (Number.isFinite(leftTime) ? leftTime : -Infinity);
      if (timeOrder !== 0) return timeOrder;
      // Stable tie-break independent of the input order returned by the API.
      return right.id.localeCompare(left.id);
    })[0];
  if (latest) {
    return <Navigate to={`/runs/${latest.id}`} replace />;
  }
  return (
    <>
      {header}
      {runsRefreshNotice}
      <div className="panel">
        <EmptyBlock
          icon={<DataBarVerticalRegular />}
          title="No completed benchmark results yet"
          action={
            <Button appearance="primary" icon={<PlayCircleRegular />} onClick={() => navigate("/benchmarks")}>
              Build a benchmark
            </Button>
          }
        >
          Results are opened from a specific run so datasets, comparability checks, and query-level evidence always
          travel together. Once a run has at least one completed call, this page routes to the latest one. You can
          always open any earlier run from <strong>Runs</strong>.
        </EmptyBlock>
      </div>
    </>
  );
}
