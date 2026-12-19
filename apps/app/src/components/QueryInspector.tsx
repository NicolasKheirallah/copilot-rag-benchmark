import {
  Button,
  DrawerBody,
  DrawerHeader,
  DrawerHeaderTitle,
  OverlayDrawer,
  Tab,
  TabList,
} from "@fluentui/react-components";
import { DismissRegular } from "@fluentui/react-icons";
import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState } from "react";
import { api, formatApiError } from "../api/client";
import type { HitRecord, QueryDetail, QueryDetailProvider } from "../api/types";
import {
  errorRemediation,
  formatDateTime,
  formatMetric,
  formatMs,
  humanizeCategory,
  humanizeKey,
  humanizeToken,
} from "../lib/format";
import { safeHttpUrl } from "../lib/url";
import {
  CopyButton,
  EmptyBlock,
  ErrorBlock,
  InlineNotice,
  LoadingBlock,
  ToneBadge,
} from "./ui";

type InspectorTab = "evidence" | "metrics" | "judgments" | "trace";

function snippetIsLong(text: string): boolean {
  return text.length > 380 || text.split("\n").length > 3;
}

function gradeBadge(hit: HitRecord, relevanceThreshold: number) {
  if (hit.document_id === null) return <ToneBadge tone="danger">Unmapped hit</ToneBadge>;
  if (hit.judged_grade === null || hit.judged_grade === undefined) {
    return <ToneBadge tone="neutral">Unjudged · non-relevant</ToneBadge>;
  }
  if (hit.judged_grade >= relevanceThreshold) {
    return <ToneBadge tone={hit.judged_grade >= 2 ? "success" : "brand"}>Judged relevant · grade {hit.judged_grade}</ToneBadge>;
  }
  if (hit.judged_grade > 0) {
    return (
      <ToneBadge tone="neutral">
        Judged grade {hit.judged_grade} · below threshold {relevanceThreshold}
      </ToneBadge>
    );
  }
  return <ToneBadge tone="warning">Judged non-relevant · grade 0</ToneBadge>;
}

function hitScore(hit: HitRecord): string {
  if (hit.score === null || hit.score === undefined) return `no numeric score · ${hit.score_kind}`;
  return `${formatMetric(hit.score, 4)} · ${hit.score_kind}`;
}

function HitCard({ hit, relevanceThreshold }: { hit: HitRecord; relevanceThreshold: number }) {
  const long = snippetIsLong(hit.text);
  const sourceUrl = safeHttpUrl(hit.source_url);
  const metadata = {
    native_ids: hit.native_ids,
    metadata: hit.metadata,
    document_metadata: hit.document_metadata,
  };
  return (
    <li className="hit-card">
      <div className="hit-head">
        <span className="hit-rank" aria-label={`Rank ${hit.rank}`}>
          {hit.rank}
        </span>
        <div className="hit-copy">
          <div className="hit-title">{hit.title || "(untitled provider result)"}</div>
          <span className="hit-source">
            {hit.document_id ? `Mapped corpus document: ${hit.document_id}` : "Not mapped to a corpus document"} · score{" "}
            {hitScore(hit)}
          </span>
        </div>
        <div>{gradeBadge(hit, relevanceThreshold)}</div>
      </div>
      <div className="hit-meta-row">
        {sourceUrl ? (
          <a href={sourceUrl} target="_blank" rel="noopener noreferrer" className="break">
            Open source
          </a>
        ) : hit.source_url ? (
          <span className="tone-warning">Source URL withheld (not HTTP/HTTPS)</span>
        ) : (
          <span>No source URL</span>
        )}
        {hit.passage_id ? <span>Passage: {hit.passage_id}</span> : null}
        {hit.document_id === null ? <span>Unmapped hits still occupy rank slots.</span> : null}
      </div>
      {hit.text ? (
        <>
          {!long ? <p className="hit-snippet">{hit.text}</p> : null}
          <details className="hit-full" open={false}>
            <summary>{long ? "Show retrieved passage" : "Show exact retrieved text"}</summary>
            <pre>{hit.text}</pre>
          </details>
        </>
      ) : (
        <p className="hit-snippet muted">The provider returned no passage text for this hit.</p>
      )}
      <details className="hit-full">
        <summary>Source metadata and provider identifiers</summary>
        <pre>{JSON.stringify(metadata, null, 2)}</pre>
      </details>
    </li>
  );
}

function ProviderTabList({
  providers,
  selected,
  onSelect,
}: {
  providers: QueryDetailProvider[];
  selected: string | null;
  onSelect: (providerId: string) => void;
}) {
  if (providers.length <= 1) return null;
  return (
    <TabList
      className="provider-tabs"
      size="small"
      selectedValue={selected ?? ""}
      onTabSelect={(_, data) => onSelect(data.value as string)}
      aria-label="Choose provider for this query"
    >
      {providers.map((provider) => (
        <Tab key={provider.provider_id} value={provider.provider_id}>
          {provider.name}
        </Tab>
      ))}
    </TabList>
  );
}

export function QueryInspector({
  runId,
  queryId,
  k,
  refreshToken,
  relevanceThreshold = 1,
  onClose,
}: {
  runId: string;
  queryId: string | null;
  k: number;
  refreshToken?: string;
  relevanceThreshold?: number;
  onClose: () => void;
}) {
  const [tab, setTab] = useState<InspectorTab>("evidence");
  const [providerId, setProviderId] = useState<string | null>(null);
  useEffect(() => {
    setTab("evidence");
    setProviderId(null);
  }, [queryId]);

  const detailQuery = useQuery({
    // The run dashboard polls an active run; `refreshToken` changes with its
    // progress/status so an open inspector never keeps a stale or pending
    // snapshot after the provider call has finished.
    queryKey: ["queryDetail", runId, queryId, refreshToken ?? "current"],
    queryFn: ({ signal }) => api.queryDetail(runId, queryId as string, signal),
    enabled: Boolean(queryId),
    staleTime: 5_000,
    // Retain only the same query's previous detail while a progress-token
    // refresh is pending (or if it fails); never show another query's evidence.
    placeholderData: (previousData, previousQuery) =>
      previousQuery?.queryKey[1] === runId && previousQuery?.queryKey[2] === queryId
        ? previousData
        : undefined,
  });
  const lastDetailRef = useRef<{ queryId: string; detail: QueryDetail } | null>(null);
  useEffect(() => {
    if (queryId && detailQuery.data) {
      lastDetailRef.current = { queryId, detail: detailQuery.data };
    }
  }, [queryId, detailQuery.data]);
  const detail =
    detailQuery.data ?? (queryId && lastDetailRef.current?.queryId === queryId ? lastDetailRef.current.detail : undefined);
  const providers = detail?.providers ?? [];
  const activeProviderId =
    providers.find((provider) => provider.provider_id === providerId)?.provider_id ??
    providers[0]?.provider_id ??
    null;
  const activeProvider = providers.find((provider) => provider.provider_id === activeProviderId) ?? null;
  const metricKeys = useMemo(() => {
    const keys = new Set<string>();
    for (const provider of providers) {
      for (const key of Object.keys(provider.metrics)) keys.add(key);
    }
    return [...keys].sort((a, b) => {
      const order = ["precision", "recall", "hit_rate", "mrr", "map", "ndcg", "duplicate_rate", "missing_source_rate"];
      const [aBase] = a.split("@");
      const [bBase] = b.split("@");
      return order.indexOf(aBase) - order.indexOf(bBase) || a.localeCompare(b);
    });
  }, [providers]);

  const query = detail?.query;
  const showProviderPicker = tab === "evidence" || tab === "trace";
  const rawForCopy = activeProvider?.response?.raw_response
    ? JSON.stringify(activeProvider.response.raw_response, null, 2)
    : "";

  return (
    <OverlayDrawer
      open={Boolean(queryId)}
      onOpenChange={(_, data) => {
        if (!data.open) onClose();
      }}
      position="end"
      size="large"
      className="query-drawer"
      aria-label="Query inspector"
    >
      <DrawerHeader>
        <DrawerHeaderTitle
          action={
            <Button
              appearance="subtle"
              icon={<DismissRegular />}
              aria-label="Close query inspector"
              onClick={onClose}
            />
          }
        >
          <span className="drawer-title-block">
            <span className="drawer-title-text">Query Inspector</span>
            <span className="drawer-meta">
              {queryId ? <code>{queryId}</code> : null}
              {query ? (
                <>
                  <span>{humanizeCategory(query.category)}</span>
                  <span>{query.language}</span>
                  <span>{humanizeToken(query.difficulty)}</span>
                </>
              ) : null}
            </span>
          </span>
        </DrawerHeaderTitle>
      </DrawerHeader>
      <DrawerBody>
        {detailQuery.isLoading && !detail ? (
          <LoadingBlock label="Loading query evidence and trace…" />
        ) : null}
        {detailQuery.isError && !detail ? (
          <ErrorBlock message={formatApiError(detailQuery.error)} onRetry={() => void detailQuery.refetch()} />
        ) : null}
        {detailQuery.isError && detail ? (
          <InlineNotice intent="warning" title="Query evidence refresh interrupted">
            Showing the last loaded query evidence; a background refresh failed.{" "}
            <Button size="small" appearance="subtle" onClick={() => void detailQuery.refetch()}>
              Retry
            </Button>
          </InlineNotice>
        ) : null}
        {detail && query ? (
          <>
            <p className="query-question">{query.text}</p>
            {query.filters && Object.keys(query.filters).length > 0 ? (
              <div className="row" style={{ marginBottom: 8 }}>
                <ToneBadge tone="brand">Filtered query</ToneBadge>
                <code>{JSON.stringify(query.filters)}</code>
              </div>
            ) : null}
            {query.access_context ? (
              <p className="small muted" style={{ marginBottom: 8 }}>
                Access context: <strong>{query.access_context.principal}</strong>
                {query.access_context.groups.length
                  ? ` · groups ${query.access_context.groups.join(", ")}`
                  : " · no groups"}
                . Remote providers trim against the signed-in tenant identity, which comparability checks must attest.
              </p>
            ) : null}

            <TabList
              selectedValue={tab}
              onTabSelect={(_, data) => setTab(data.value as InspectorTab)}
              aria-label="Query inspector sections"
            >
              <Tab value="evidence">Evidence</Tab>
              <Tab value="metrics">Metrics</Tab>
              <Tab value="judgments">Judgments</Tab>
              <Tab value="trace">Trace &amp; raw</Tab>
            </TabList>

            {tab === "evidence" && activeProvider ? (
              <>
                <ProviderTabList providers={providers} selected={activeProviderId} onSelect={setProviderId} />
                <div className="detail-section">
                  <div className="row" style={{ justifyContent: "space-between", marginBottom: 5 }}>
                    <h3 className="detail-heading">{activeProvider.name}</h3>
                    <div className="row">
                      <ToneBadge tone={activeProvider.status === "completed" ? "success" : activeProvider.status === "failed" ? "danger" : "neutral"}>
                        {activeProvider.status}
                      </ToneBadge>
                      <ToneBadge tone={activeProvider.execution_mode === "local" ? "success" : activeProvider.execution_mode === "fixture" ? "warning" : "brand"}>
                        {activeProvider.execution_mode}
                      </ToneBadge>
                    </div>
                  </div>
                  {activeProvider.error ? (
                    <>
                      <InlineNotice
                        intent="error"
                        title={`${activeProvider.error.code} · ${activeProvider.error.error_class}`}
                      >
                        {activeProvider.error.message}
                      </InlineNotice>
                      <p className="small muted" style={{ marginTop: 6, marginBottom: 0 }}>
                        <strong>Next step:</strong> {errorRemediation(activeProvider.error.code)}
                      </p>
                    </>
                  ) : null}
                  {activeProvider.response ? (
                    <>
                      <div className="metrics-mini-grid">
                        {["ndcg", "recall", "precision", "mrr", "map"].map((base) => {
                          const key = `${base}@${k}`;
                          return (
                            <div className="metrics-mini" key={key}>
                              <span className="metric-mini-label">{humanizeKey(key)}</span>
                              <span className="metric-mini-value">{formatMetric(activeProvider.metrics[key])}</span>
                            </div>
                          );
                        })}
                        <div className="metrics-mini">
                          <span className="metric-mini-label">Latency</span>
                          <span className="metric-mini-value">{formatMs(activeProvider.latency_ms)}</span>
                        </div>
                      </div>
                      <p className="score-explainer">
                        <strong>Ranking policy:</strong> {activeProvider.response.ranking_policy}.{" "}
                        <strong>Score semantics:</strong> {activeProvider.response.score_semantics}
                      </p>
                      <p className="score-explainer">
                        Native scores are provider-local diagnostics and are never compared numerically across providers.
                        Order and explicit judgments drive the retrieval metrics.
                      </p>
                    </>
                  ) : activeProvider.status !== "failed" ? (
                    <p className="small muted">No provider response has been checkpointed for this query yet.</p>
                  ) : null}

                  {activeProvider.hits.length > 0 ? (
                    <>
                      <div className="detail-section">
                        <h3 className="detail-heading">
                          Retrieved results ({activeProvider.hits.length} within top-{k})
                        </h3>
                        <p className="small muted">
                          Showing the provider's canonical hits in evaluated order. Expand a card for exact text and
                          preserved metadata; unjudged documents are treated as non-relevant, not as errors.
                        </p>
                      </div>
                      <ol className="hit-list">
                        {activeProvider.hits.map((hit, index) => (
                          <HitCard
                            key={`${hit.rank}-${hit.document_id ?? "unmapped"}-${index}`}
                            hit={hit}
                            relevanceThreshold={relevanceThreshold}
                          />
                        ))}
                      </ol>
                    </>
                  ) : activeProvider.status === "completed" ? (
                    <div className="detail-section">
                      <EmptyBlock title="No hits returned">
                        This is a valid empty result. Recall, Hit Rate, nDCG, MRR, and MAP are 0 where relevant document
                        sets are non-empty; precision is 0/K. Recall-type metrics stay undefined only when a query has no
                        relevant judgments.
                      </EmptyBlock>
                    </div>
                  ) : null}
                </div>
              </>
            ) : null}

            {tab === "metrics" ? (
              <>
                <div className="detail-section">
                  <h3 className="detail-heading">Per-query metrics by provider</h3>
                  <div className="table-wrap">
                    <table className="data-table">
                      <caption className="sr-only">Per-query metrics for each provider</caption>
                      <thead>
                        <tr>
                          <th scope="col">Provider</th>
                          <th scope="col">Status</th>
                          {metricKeys.map((key) => (
                            <th scope="col" className="num" key={key}>
                              {humanizeKey(key)}
                            </th>
                          ))}
                          <th scope="col" className="num">
                            Latency
                          </th>
                          <th scope="col" className="num">
                            Worker claims
                          </th>
                        </tr>
                      </thead>
                      <tbody>
                        {providers.map((provider) => (
                          <tr key={provider.provider_id}>
                            <th scope="row">{provider.name}</th>
                            <td>
                              <ToneBadge tone={provider.status === "completed" ? "success" : provider.status === "failed" ? "danger" : "neutral"}>
                                {provider.status}
                              </ToneBadge>
                            </td>
                            {metricKeys.map((key) => (
                              <td className="num" key={key}>
                                {formatMetric(provider.metrics[key])}
                              </td>
                            ))}
                            <td className="num">{formatMs(provider.latency_ms)}</td>
                            <td className="num">{provider.attempts}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <p className="small muted" style={{ marginTop: 10 }}>
                    These values are computed against this query's qrels at K={k} using the run's relevance threshold
                    ({relevanceThreshold}). Duplicate mapped and unmapped hits occupy zero-gain rank slots without
                    promoting later results. A failed call has no ordinary metric value and is penalized in the
                    intent-to-treat gate series; it also contributes to error rate.
                  </p>
                </div>
                <div className="detail-section">
                  <h3 className="detail-heading">Run-level handling for this query</h3>
                  <p className="expected-answer">
                    {detail.judgments.filter((judgment) => judgment.grade > 0).length} positive judgment(s),{" "}
                    {detail.judgments.filter((judgment) => judgment.grade === 0).length} explicit grade-0 judgment(s).
                    Unjudged returned documents are assigned zero gain and do not count as relevant.
                  </p>
                </div>
              </>
            ) : null}

            {tab === "judgments" ? (
              <>
                <div className="detail-section">
                  <h3 className="detail-heading">Expected answer</h3>
                  {query.expected_answer ? (
                    <p className="expected-answer">{query.expected_answer}</p>
                  ) : (
                    <p className="small muted">No expected answer recorded for this query.</p>
                  )}
                </div>
                <div className="detail-section">
                  <h3 className="detail-heading">Relevance judgments</h3>
                  {detail.judgments.length === 0 ? (
                    <EmptyBlock title="No qrels for this query">
                      Metrics that rely on relevance are undefined; this is a data gap, not a zero score.
                    </EmptyBlock>
                  ) : (
                    <div className="table-wrap">
                      <table className="data-table">
                        <caption className="sr-only">Judgments for this query</caption>
                        <thead>
                          <tr>
                            <th scope="col">Document</th>
                            <th scope="col" className="num">
                              Grade
                            </th>
                            <th scope="col">Rationale</th>
                          </tr>
                        </thead>
                        <tbody>
                          {detail.judgments
                            .slice()
                            .sort((a, b) => b.grade - a.grade || a.document_id.localeCompare(b.document_id))
                            .map((judgment) => (
                              <tr key={judgment.document_id}>
                                <th scope="row">
                                  {judgment.title || judgment.document_id}
                                  <code>{judgment.document_id}</code>
                                </th>
                                <td className="num">
                                  <ToneBadge tone={judgment.grade > 0 ? (judgment.grade >= 2 ? "success" : "brand") : "neutral"}>
                                    {judgment.grade}
                                  </ToneBadge>
                                </td>
                                <td>{judgment.rationale || <span className="muted">—</span>}</td>
                              </tr>
                            ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
                <div className="detail-section">
                  <h3 className="detail-heading">Supporting evidence recorded with the query</h3>
                  {query.supporting_evidence.length === 0 ? (
                    <p className="small muted">No supporting passage was recorded.</p>
                  ) : (
                    <ul className="issue-list">
                      {query.supporting_evidence.map((evidence, index) => (
                        <li className="issue-row" key={index} style={{ gridTemplateColumns: "1fr" }}>
                          <div>
                            {evidence.document_id ? <code>{evidence.document_id}</code> : null}
                            <span>{evidence.passage || "(no quote)"}</span>
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </>
            ) : null}

            {tab === "trace" && activeProvider ? (
              <>
                <ProviderTabList providers={providers} selected={activeProviderId} onSelect={setProviderId} />
                <div className="detail-section">
                  <div className="row" style={{ justifyContent: "space-between", marginBottom: 7 }}>
                    <h3 className="detail-heading">{activeProvider.name} · execution trace</h3>
                    {rawForCopy ? <CopyButton value={rawForCopy} label="Copy raw response" /> : null}
                  </div>
                  <dl className="trace-list">
                    <div className="trace-row">
                      <dt>Status</dt>
                      <dd>{activeProvider.status}</dd>
                    </div>
                    <div className="trace-row">
                      <dt>Worker claims</dt>
                      <dd>{activeProvider.attempts}</dd>
                    </div>
                    <div className="trace-row">
                      <dt>Started</dt>
                      <dd>{formatDateTime(activeProvider.started_at)}</dd>
                    </div>
                    <div className="trace-row">
                      <dt>Finished</dt>
                      <dd>{formatDateTime(activeProvider.finished_at)}</dd>
                    </div>
                    <div className="trace-row">
                      <dt>Client latency</dt>
                      <dd>{formatMs(activeProvider.latency_ms)}</dd>
                    </div>
                    {activeProvider.response ? (
                      <>
                        <div className="trace-row">
                          <dt>Retries / throttled</dt>
                          <dd>
                            {activeProvider.response.retry_count} retries · {activeProvider.response.throttled_count} throttling
                            events
                          </dd>
                        </div>
                        <div className="trace-row">
                          <dt>Usage</dt>
                          <dd>
                            <code>{JSON.stringify(activeProvider.response.usage)}</code>
                          </dd>
                        </div>
                        <div className="trace-row">
                          <dt>Cost observation</dt>
                          <dd>
                            <code>{JSON.stringify(activeProvider.response.cost)}</code>
                          </dd>
                        </div>
                      </>
                    ) : null}
                  </dl>
                  {activeProvider.error ? (
                    <div style={{ marginTop: 10 }}>
                      <InlineNotice intent="error" title={`${activeProvider.error.code} · ${activeProvider.error.error_class}`}>
                        {activeProvider.error.message}
                        {activeProvider.error.http_status ? ` (HTTP ${activeProvider.error.http_status})` : ""}
                      </InlineNotice>
                      <p className="small muted" style={{ marginTop: 6, marginBottom: 0 }}>
                        <strong>Next step:</strong> {errorRemediation(activeProvider.error.code)}
                      </p>
                    </div>
                  ) : null}
                </div>
                {activeProvider.response ? (
                  <div className="detail-section">
                    <h3 className="detail-heading">Adapter diagnostics</h3>
                    <pre className="raw-pre">{JSON.stringify(activeProvider.response.diagnostics, null, 2)}</pre>
                    <details className="raw-details">
                      <summary>Raw provider response (preserved locally when raw storage is enabled)</summary>
                      {activeProvider.response.raw_response ? (
                        <pre className="raw-pre">{JSON.stringify(activeProvider.response.raw_response, null, 2)}</pre>
                      ) : (
                        <p className="small muted">
                          No raw payload was emitted for this response. Local reference providers produce canonical results
                          from the frozen corpus; for remote adapters, check whether store_raw_responses was disabled.
                        </p>
                      )}
                    </details>
                    <details className="raw-details">
                      <summary>Full evaluated response record</summary>
                      <pre className="raw-pre">
                        {JSON.stringify(
                          { ...activeProvider.response, raw_response: activeProvider.response.raw_response ? "[see raw response above]" : null },
                          null,
                          2,
                        )}
                      </pre>
                    </details>
                  </div>
                ) : null}
                <p className="small muted" style={{ marginTop: 12 }}>
                  Client latency is measured around the provider call, including adapter overhead and retries. Provider
                  server latency and time-to-first-token are not separately observable by this v0.1 benchmark.
                </p>
              </>
            ) : null}
          </>
        ) : null}
      </DrawerBody>
    </OverlayDrawer>
  );
}
