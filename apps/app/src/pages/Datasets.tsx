import { Button, Checkbox, Input, Tab, TabList } from "@fluentui/react-components";
import {
  ArrowDownloadRegular,
  ArrowLeftRegular,
  ArrowRightRegular,
  DatabaseRegular,
  SearchRegular,
} from "@fluentui/react-icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useDeferredValue, useMemo, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api, formatApiError } from "../api/client";
import type {
  DatasetDetail,
  DatasetImportResult,
  DatasetSummary,
  QueryRecord,
  SyntheticDatasetGenerationResult,
  ValidationIssue,
} from "../api/types";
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
  humanizeCategory,
  humanizeToken,
} from "../lib/format";

type DatasetTab = "queries" | "corpus" | "relevance" | "validation";

function readFileAsText(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(typeof reader.result === "string" ? reader.result : "");
    reader.onerror = () => reject(reader.error ?? new Error("The selected file could not be read."));
    reader.readAsText(file);
  });
}

function severityTone(severity: ValidationIssue["severity"]): "danger" | "warning" | "brand" {
  if (severity === "error") return "danger";
  if (severity === "warning") return "warning";
  return "brand";
}

function LanguageBars({ counts, label }: { counts: Record<string, number>; label: string }) {
  const total = Object.values(counts).reduce((sum, count) => sum + count, 0) || 1;
  const entries = Object.entries(counts).sort((a, b) => b[1] - a[1]);
  if (entries.length === 0) return <p className="small muted">No {label} languages recorded.</p>;
  return (
    <div className="language-bars" role="list" aria-label={`${label} language distribution`}>
      {entries.map(([language, count]) => (
        <div role="listitem" key={language}>
          <div className="language-bar-head">
            <span>{language}</span>
            <span>
              {count} · {((count / total) * 100).toFixed(0)}%
            </span>
          </div>
          <div className="language-bar-track" aria-hidden>
            <div className="language-bar-fill" style={{ width: `${Math.max(2, (count / total) * 100)}%` }} />
          </div>
        </div>
      ))}
    </div>
  );
}

export function DatasetsPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const deferredSearch = useDeferredValue(search);
  const [syntheticDatasetId, setSyntheticDatasetId] = useState("synthetic-enterprise");
  const [syntheticVersion, setSyntheticVersion] = useState("1.0.1");
  const [syntheticSeed, setSyntheticSeed] = useState("20260717");
  const [syntheticReplace, setSyntheticReplace] = useState(false);
  const [generatedSynthetic, setGeneratedSynthetic] = useState<SyntheticDatasetGenerationResult | null>(null);
  const [importedDataset, setImportedDataset] = useState<DatasetImportResult | null>(null);
  const [datasetImportError, setDatasetImportError] = useState("");
  const datasetsQuery = useQuery({
    queryKey: ["datasets"],
    queryFn: ({ signal }) => api.datasets(signal),
  });
  const syntheticMutation = useMutation({
    mutationFn: (payload: { seed: number; dataset_id: string; version: string; replace: boolean }) =>
      api.generateSyntheticDataset(payload),
    onSuccess: (result) => {
      setGeneratedSynthetic(result);
      setSyntheticReplace(false);
      void queryClient.invalidateQueries({ queryKey: ["datasets"] });
    },
  });
  function resetSyntheticFeedback(): void {
    syntheticMutation.reset();
    setGeneratedSynthetic(null);
  }
  const datasetImportMutation = useMutation({
    mutationFn: (dataset: Record<string, unknown>) => api.importDataset(dataset),
    onSuccess: (result) => {
      setImportedDataset(result);
      setDatasetImportError("");
      void queryClient.invalidateQueries({ queryKey: ["datasets"] });
    },
  });
  async function importDatasetFile(file: File): Promise<void> {
    datasetImportMutation.reset();
    setImportedDataset(null);
    setDatasetImportError("");
    if (file.size > 2_000_000) {
      setDatasetImportError("Dataset JSON file is larger than the 2 MB local API body limit.");
      return;
    }
    let parsed: unknown;
    try {
      parsed = JSON.parse(await readFileAsText(file));
    } catch {
      setDatasetImportError("Dataset import requires valid JSON containing a full canonical dataset bundle.");
      return;
    }
    if (parsed === null || typeof parsed !== "object" || Array.isArray(parsed)) {
      setDatasetImportError("Dataset import requires a JSON object with manifest, documents, queries and judgments.");
      return;
    }
    datasetImportMutation.mutate(parsed as Record<string, unknown>);
  }
  const syntheticSeedNumber = Number(syntheticSeed);
  const syntheticFormValid =
    /^[0-9]+$/.test(syntheticSeed) &&
    Number.isSafeInteger(syntheticSeedNumber) &&
    syntheticSeedNumber >= 0 &&
    syntheticSeedNumber <= 2_147_483_647 &&
    /^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$/.test(syntheticDatasetId) &&
    /^[A-Za-z0-9][A-Za-z0-9._+-]{0,63}$/.test(syntheticVersion);

  const header = (
    <PageHeader
      eyebrow="Evidence base"
      title="Datasets"
      subtitle="Versioned queries, corpus documents, and relevance judgments that anchor every comparison."
      actions={
        <Button appearance="primary" onClick={() => navigate("/benchmarks")}>
          Use a dataset in a benchmark
        </Button>
      }
    />
  );

  if (datasetsQuery.isLoading) {
    return (
      <>
        {header}
        <LoadingBlock label="Loading local datasets…" />
      </>
    );
  }
  if (!datasetsQuery.data) {
    return (
      <>
        {header}
        <ErrorBlock message={formatApiError(datasetsQuery.error)} onRetry={() => void datasetsQuery.refetch()} />
      </>
    );
  }
  const datasets = datasetsQuery.data.datasets;
  const datasetsRefreshNotice = datasetsQuery.isError ? (
    <InlineNotice intent="warning" title="Datasets refresh interrupted">
      Showing the last loaded dataset inventory; a background refresh failed.{" "}
      <Button size="small" appearance="subtle" onClick={() => void datasetsQuery.refetch()}>
        Retry
      </Button>
    </InlineNotice>
  ) : null;
  const needle = deferredSearch.trim().toLowerCase();
  const filtered = datasets.filter((item) =>
    `${item.manifest.id} ${item.manifest.version} ${item.manifest.name} ${item.manifest.description} ${item.manifest.tags.join(" ")}`
      .toLowerCase()
      .includes(needle),
  );

  return (
    <>
      {header}
      <div className="stack">
        {datasetsRefreshNotice}
        <div className="panel panel-muted">
          <div className="row" style={{ justifyContent: "space-between" }}>
            <div>
              <strong>Local dataset workspace.</strong>{" "}
              <span className="small muted">
                Import JSON, JSONL, CSV, Parquet, BEIR, or TREC-style qrels; every version is checksummed.
                Use the CLI for JSONL/BEIR/CSV/Parquet, or generate or import canonical dataset JSON below.
              </span>
            </div>
            <ToneBadge tone="success">Local only · no upload</ToneBadge>
          </div>
        </div>

        <section className="panel" aria-labelledby="synthetic-generator-heading">
          <SectionHeader
            title="Generate synthetic dataset"
            note="Deterministic offline fixture · not enterprise performance evidence"
          />
          <span className="sr-only" id="synthetic-generator-heading">
            Generate synthetic dataset
          </span>
          <p className="small muted">
            Generates the built-in 52-document, 27-query suite with access-control, multilingual, multi-hop and
            conflicting-evidence traps. The dataset is marked synthetic. Existing <code>id@version</code> is refused
            unless you explicitly check replace. Nothing leaves this workspace.
          </p>
          <div className="field-grid">
            <div className="form-field">
              <label htmlFor="synthetic-dataset-id">Dataset ID</label>
              <Input
                id="synthetic-dataset-id"
                value={syntheticDatasetId}
                onChange={(_, data) => {
                  setSyntheticDatasetId(data.value);
                  resetSyntheticFeedback();
                }}
                disabled={syntheticMutation.isPending}
              />
            </div>
            <div className="form-field">
              <label htmlFor="synthetic-version">Dataset version</label>
              <Input
                id="synthetic-version"
                value={syntheticVersion}
                onChange={(_, data) => {
                  setSyntheticVersion(data.value);
                  resetSyntheticFeedback();
                }}
                disabled={syntheticMutation.isPending}
              />
            </div>
            <div className="form-field">
              <label htmlFor="synthetic-seed">Generator seed</label>
              <Input
                id="synthetic-seed"
                type="number"
                min={0}
                max={2147483647}
                value={syntheticSeed}
                onChange={(_, data) => {
                  setSyntheticSeed(data.value);
                  resetSyntheticFeedback();
                }}
                disabled={syntheticMutation.isPending}
              />
            </div>
          </div>
          <label className="lab-checkbox">
            <input
              type="checkbox"
              checked={syntheticReplace}
              disabled={syntheticMutation.isPending}
              onChange={(event) => {
                setSyntheticReplace(event.target.checked);
                resetSyntheticFeedback();
              }}
            />
            <span>
              <strong>Replace existing version</strong>{" "}
              <span className="small muted">
                Explicitly overwrite the same dataset ID and version in this workspace.
              </span>
            </span>
          </label>
          <div className="row">
            <Button
              appearance="primary"
              disabled={!syntheticFormValid || syntheticMutation.isPending}
              onClick={() =>
                syntheticMutation.mutate({
                  seed: syntheticSeedNumber,
                  dataset_id: syntheticDatasetId,
                  version: syntheticVersion,
                  replace: syntheticReplace,
                })
              }
            >
              {syntheticMutation.isPending ? "Generating synthetic dataset…" : "Generate synthetic dataset"}
            </Button>
            <span className="small muted">
              {syntheticFormValid
                ? "Generates locally and adds a checksummed dataset version."
                : "Use a valid dataset ID, version and an integer seed from 0 to 2147483647."}
            </span>
          </div>
          {syntheticMutation.isError ? (
            <InlineNotice intent="error" title="Synthetic dataset generation failed">
              {formatApiError(syntheticMutation.error)}
            </InlineNotice>
          ) : null}
          {generatedSynthetic ? (
            <InlineNotice intent="success" title="Synthetic dataset generated">
              {generatedSynthetic.dataset}: {formatNumber(generatedSynthetic.documents)} documents,{" "}
              {formatNumber(generatedSynthetic.queries)} queries, {formatNumber(generatedSynthetic.judgments)} judgments
              ({generatedSynthetic.replaced ? "explicitly replaced" : "new version"}). This validates benchmark
              machinery only, not enterprise performance.{" "}
              <Button
                appearance="subtle"
                size="small"
                onClick={() =>
                  navigate(
                    `/datasets/${encodeURIComponent(generatedSynthetic.dataset_id)}?version=${encodeURIComponent(generatedSynthetic.version)}`,
                  )
                }
              >
                Open generated dataset
              </Button>
            </InlineNotice>
          ) : null}
        </section>

        <section className="panel" aria-labelledby="dataset-import-heading">
          <SectionHeader
            title="Import dataset JSON"
            note="Canonical bundle · validated locally · no upload"
          />
          <span className="sr-only" id="dataset-import-heading">
            Import dataset JSON
          </span>
          <p className="small muted">
            Choose a canonical dataset JSON file previously downloaded from a dataset detail page. It must contain
            <code>manifest</code>, <code>documents</code>, <code>queries</code> and <code>judgments</code>. Files are
            limited to 2 MB by the local API. Existing <code>id@version</code> is refused; use the CLI for replace or
            JSONL, BEIR, CSV and Parquet.
          </p>
          <div className="row">
            <label htmlFor="dataset-import-file">Dataset JSON file</label>
            <input
              id="dataset-import-file"
              type="file"
              accept=".json,application/json"
              disabled={datasetImportMutation.isPending}
              onChange={(event) => {
                const file = event.target.files?.[0];
                event.target.value = "";
                if (file) void importDatasetFile(file);
              }}
            />
            {datasetImportMutation.isPending ? <span className="small muted">Importing dataset…</span> : null}
          </div>
          {datasetImportError ? (
            <InlineNotice intent="error" title="Dataset import failed">
              {datasetImportError}
            </InlineNotice>
          ) : null}
          {datasetImportMutation.isError ? (
            <InlineNotice intent="error" title="Dataset import failed">
              {formatApiError(datasetImportMutation.error)}
            </InlineNotice>
          ) : null}
          {importedDataset ? (
            <InlineNotice intent="success" title="Dataset imported">
              {importedDataset.dataset}: {formatNumber(importedDataset.documents)} documents,{" "}
              {formatNumber(importedDataset.queries)} queries, {formatNumber(importedDataset.judgments)} judgments.{" "}
              {importedDataset.synthetic
                ? "Synthetic provenance is preserved; this validates machinery only, not enterprise performance."
                : "Declared provenance was preserved."}{" "}
              <Button
                appearance="subtle"
                size="small"
                onClick={() =>
                  navigate(
                    `/datasets/${encodeURIComponent(importedDataset.dataset_id)}?version=${encodeURIComponent(importedDataset.version)}`,
                  )
                }
              >
                Open imported dataset
              </Button>
            </InlineNotice>
          ) : null}
        </section>

        {datasets.length === 0 ? (
          <div className="panel">
            <EmptyBlock
              icon={<DatabaseRegular />}
              title="No datasets in this workspace"
              action={
                <Button appearance="primary" onClick={() => navigate("/benchmarks")}>
                  Open benchmark builder
                </Button>
              }
            >
              Use the synthetic generator or canonical JSON import above for a deterministic fixture, or run
              <code>copilot-rag-benchmark datasets import &lt;path&gt; --id &lt;id&gt;</code> from the workspace terminal
              to import JSONL, BEIR, CSV or Parquet datasets.
            </EmptyBlock>
          </div>
        ) : (
          <section className="panel panel-flush" aria-labelledby="dataset-inventory-heading">
            <div style={{ padding: "16px 18px 0" }}>
              <SectionHeader
                title="Dataset inventory"
                note={`${datasets.length} versioned ${datasets.length === 1 ? "dataset" : "datasets"} in this workspace`}
              />
              <div className="table-toolbar">
                <div className="table-toolbar-group">
                  <Input
                    value={search}
                    onChange={(_, data) => setSearch(data.value)}
                    placeholder="Filter by name, id, tag…"
                    aria-label="Filter datasets"
                    contentBefore={<SearchRegular />}
                  />
                </div>
                <span className="table-count">
                  Showing {filtered.length} of {datasets.length}
                </span>
              </div>
            </div>
            {filtered.length === 0 ? (
              <EmptyBlock title="No dataset matches that filter">Try the dataset id, name, or a tag.</EmptyBlock>
            ) : (
              <div className="table-wrap" style={{ borderLeft: 0, borderRight: 0, borderBottom: 0, borderRadius: 0 }}>
                <table className="data-table">
                  <caption className="sr-only">Local dataset inventory</caption>
                  <thead>
                    <tr>
                      <th scope="col">Dataset</th>
                      <th scope="col">Provenance</th>
                      <th scope="col" className="num">
                        Documents
                      </th>
                      <th scope="col" className="num">
                        Queries
                      </th>
                      <th scope="col" className="num">
                        Judgments
                      </th>
                      <th scope="col">Languages</th>
                      <th scope="col">Created</th>
                      <th scope="col" className="shrink">
                        <span className="sr-only">Open</span>
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {filtered.map((summary) => (
                      <tr key={`${summary.manifest.id}@${summary.manifest.version}`}>
                        <td>
                          <Link
                            className="recent-run-link"
                            to={`/datasets/${encodeURIComponent(summary.manifest.id)}?version=${encodeURIComponent(summary.manifest.version)}`}
                          >
                            {summary.manifest.name}
                          </Link>
                          <span className="query-id">
                            {summary.manifest.id}@{summary.manifest.version}
                          </span>
                        </td>
                        <td>
                          <div className="row">
                            {summary.manifest.synthetic ? (
                              <ToneBadge tone="warning">Synthetic</ToneBadge>
                            ) : (
                              <ToneBadge tone="neutral">User-supplied · provenance declared</ToneBadge>
                            )}
                            {summary.stats.has_acl ? <ToneBadge tone="brand">ACL scenarios</ToneBadge> : null}
                            {summary.stats.has_filters > 0 ? (
                              <ToneBadge tone="neutral">
                                {summary.stats.has_filters} filtered {summary.stats.has_filters === 1 ? "query" : "queries"}
                              </ToneBadge>
                            ) : null}
                          </div>
                        </td>
                        <td className="num">{formatNumber(summary.stats.documents)}</td>
                        <td className="num">{formatNumber(summary.stats.queries)}</td>
                        <td className="num">{formatNumber(summary.stats.judgments)}</td>
                        <td>{Object.keys(summary.stats.query_languages).join(", ") || "—"}</td>
                        <td>{formatDateTime(summary.manifest.created_at)}</td>
                        <td className="shrink">
                          <Button
                            appearance="subtle"
                            size="small"
                            icon={<ArrowRightRegular />}
                            iconPosition="after"
                            onClick={() =>
                              navigate(
                                `/datasets/${encodeURIComponent(summary.manifest.id)}?version=${encodeURIComponent(summary.manifest.version)}`,
                              )
                            }
                          >
                            Explore
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        )}
      </div>
    </>
  );
}

function QueryDetailPanel({ query }: { query: QueryRecord }) {
  const relevant = query.relevant_documents ?? [];
  return (
    <div className="panel panel-muted">
      <div className="row" style={{ justifyContent: "space-between", alignItems: "flex-start", marginBottom: 8 }}>
        <div>
          <div className="page-eyebrow">Selected query · {query.id}</div>
          <p className="query-question" style={{ fontSize: 15, lineHeight: 22, marginBottom: 4 }}>
            {query.text}
          </p>
        </div>
        <div className="row">
          <ToneBadge tone="neutral">{humanizeCategory(query.category)}</ToneBadge>
          <ToneBadge tone="brand">{query.language}</ToneBadge>
        </div>
      </div>
      {query.expected_answer ? (
        <div style={{ marginBottom: 10 }}>
          <div className="form-label">Expected answer</div>
          <p className="expected-answer">{query.expected_answer}</p>
        </div>
      ) : null}
      <div className="grid-2" style={{ gap: 14 }}>
        <div>
          <div className="form-label">Relevance judgments</div>
          {relevant.length === 0 ? (
            <p className="small muted">No judgments recorded for this query.</p>
          ) : (
            <ul className="issue-list" style={{ marginTop: 4 }}>
              {relevant.map((document) => (
                <li className="issue-row" key={`${document.document_id}-${document.grade}`}>
                  <div>
                    {document.grade > 0 ? (
                      <ToneBadge tone={document.grade >= 2 ? "success" : "brand"}>grade {document.grade}</ToneBadge>
                    ) : (
                      <ToneBadge tone="neutral">grade 0</ToneBadge>
                    )}
                  </div>
                  <div>
                    <strong>{document.title || document.document_id}</strong>
                    <code>{document.document_id}</code>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div>
          {query.supporting_evidence.length > 0 ? (
            <>
              <div className="form-label">Supporting evidence</div>
              <ul className="issue-list" style={{ marginTop: 4 }}>
                {query.supporting_evidence.map((evidence, index) => (
                  <li className="issue-row" key={index} style={{ gridTemplateColumns: "1fr" }}>
                    <div>
                      {evidence.document_id ? <code>{evidence.document_id}</code> : null}
                      <span>{evidence.passage || "Evidence span recorded without a quote."}</span>
                    </div>
                  </li>
                ))}
              </ul>
            </>
          ) : null}
          {Object.keys(query.filters).length > 0 ? (
            <div style={{ marginTop: 10 }}>
              <div className="form-label">Metadata filters</div>
              <pre className="raw-pre" style={{ maxHeight: 110 }}>
                {JSON.stringify(query.filters, null, 2)}
              </pre>
            </div>
          ) : null}
          {query.access_context ? (
            <p className="small muted" style={{ marginTop: 10, marginBottom: 0 }}>
              <strong>Access context:</strong> {query.access_context.principal}
              {query.access_context.groups.length
                ? ` · groups: ${query.access_context.groups.join(", ")}`
                : " · no groups"}
            </p>
          ) : (
            <p className="small muted" style={{ marginTop: 10, marginBottom: 0 }}>
              No access context on this query; local providers evaluate an unrestricted view.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}

export function DatasetDetailPage() {
  const { datasetId = "" } = useParams();
  const [searchParams] = useSearchParams();
  const requestedVersion = searchParams.get("version");
  const [tab, setTab] = useState<DatasetTab>("corpus");
  const [querySearch, setQuerySearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [selectedQueryId, setSelectedQueryId] = useState<string | null>(null);
  const [docSearch, setDocSearch] = useState("");
  const [docRenderLimit, setDocRenderLimit] = useState(100);
  const [judgmentSearch, setJudgmentSearch] = useState("");
  const [missingPositiveOnly, setMissingPositiveOnly] = useState(false);
  const [datasetDownloading, setDatasetDownloading] = useState(false);
  const [datasetDownloadError, setDatasetDownloadError] = useState("");
  const [archivedDownloadingSha, setArchivedDownloadingSha] = useState<string | null>(null);
  const [archivedDownloadError, setArchivedDownloadError] = useState("");

  const detailQuery = useQuery({
    queryKey: ["dataset", datasetId, requestedVersion],
    queryFn: ({ signal }) => api.dataset(datasetId, requestedVersion, signal),
    enabled: Boolean(datasetId),
  });
  const historyQuery = useQuery({
    queryKey: ["datasetHistory", datasetId, requestedVersion],
    queryFn: ({ signal }) => api.datasetHistory(datasetId, requestedVersion, signal),
    enabled: Boolean(datasetId),
  });
  const deferredQuerySearch = useDeferredValue(querySearch);
  const deferredDocSearch = useDeferredValue(docSearch);
  const deferredJudgmentSearch = useDeferredValue(judgmentSearch);

  const detail: DatasetDetail | undefined = detailQuery.data;
  const queries = detail?.queries ?? [];
  const filteredQueries = useMemo(() => {
    const needle = deferredQuerySearch.trim().toLowerCase();
    return queries.filter((query) => {
      const matchesSearch = !needle || `${query.id} ${query.text} ${query.category}`.toLowerCase().includes(needle);
      const matchesCategory = categoryFilter === "all" || query.category === categoryFilter;
      return matchesSearch && matchesCategory;
    });
  }, [queries, deferredQuerySearch, categoryFilter]);
  const filteredDocs = useMemo(() => {
    const needle = deferredDocSearch.trim().toLowerCase();
    const list = detail?.documents ?? [];
    if (!needle) return list;
    return list.filter((document) =>
      `${document.id} ${document.title} ${document.text}`.toLowerCase().includes(needle),
    );
  }, [detail, deferredDocSearch]);
  const relevanceRows = useMemo(() => {
    const needle = deferredJudgmentSearch.trim().toLowerCase();
    const judgments = detail?.judgments ?? [];
    return queries
      .map((query) => {
        const queryJudgments = judgments.filter((judgment) => judgment.query_id === query.id);
        const positive = queryJudgments.filter((judgment) => judgment.grade > 0);
        return { query, judgments: queryJudgments, positive };
      })
      .filter(({ query, judgments, positive }) => {
        const matchesSearch =
          !needle ||
          `${query.id} ${query.text} ${query.category} ${judgments
            .map((judgment) => judgment.document_id)
            .join(" ")}`
            .toLowerCase()
            .includes(needle);
        const matchesMissingPositive = !missingPositiveOnly || positive.length === 0;
        return matchesSearch && matchesMissingPositive;
      });
  }, [detail?.judgments, deferredJudgmentSearch, missingPositiveOnly, queries]);
  const selectedQuery = queries.find((query) => query.id === selectedQueryId) ?? null;

  if (detailQuery.isLoading) {
    return (
      <>
        <PageHeader eyebrow="Datasets" title="Dataset explorer" subtitle={datasetId} />
        <LoadingBlock label="Loading dataset snapshot…" />
      </>
    );
  }
  if (!detail) {
    return (
      <>
        <PageHeader eyebrow="Datasets" title="Dataset explorer" subtitle={datasetId} />
        <ErrorBlock message={formatApiError(detailQuery.error)} onRetry={() => void detailQuery.refetch()} />
      </>
    );
  }
  const datasetRefreshNotice = detailQuery.isError ? (
    <InlineNotice intent="warning" title="Dataset snapshot refresh interrupted">
      Showing the last loaded dataset snapshot; a background refresh failed.{" "}
      <Button size="small" appearance="subtle" onClick={() => void detailQuery.refetch()}>
        Retry
      </Button>
    </InlineNotice>
  ) : null;
  const manifest = detail.manifest;
  const stats = detail.stats;
  const historyRevisions = historyQuery.data?.revisions ?? [];
  const categories = Object.keys(stats.categories).sort();
  const positiveJudgments = detail.judgments.filter((judgment) => judgment.grade > 0).length;
  const docLanguages = Object.entries(stats.document_languages).sort((a, b) => b[1] - a[1]);

  async function downloadDatasetJson(): Promise<void> {
    if (datasetDownloading) return;
    setDatasetDownloading(true);
    setDatasetDownloadError("");
    try {
      const text = await api.datasetExportText(manifest.id, manifest.version);
      const blob = new Blob([text], { type: "application/json;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `${manifest.id}-${manifest.version}.dataset.json`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (error) {
      setDatasetDownloadError(formatApiError(error));
    } finally {
      setDatasetDownloading(false);
    }
  }

  async function downloadArchivedDatasetJson(revision: NonNullable<typeof historyRevisions[number]>): Promise<void> {
    const digest = revision.content_sha256;
    if (!digest || archivedDownloadingSha) return;
    setArchivedDownloadingSha(digest);
    setArchivedDownloadError("");
    try {
      const text = await api.datasetRevisionExportText(manifest.id, manifest.version, digest);
      const blob = new Blob([text], { type: "application/json;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `${manifest.id}-${manifest.version}-${digest.slice(0, 12)}.dataset.json`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (error) {
      setArchivedDownloadError(formatApiError(error));
    } finally {
      setArchivedDownloadingSha(null);
    }
  }

  return (
    <>
      <PageHeader
        eyebrow="Dataset explorer"
        title={manifest.name}
        subtitle={
          <>
            <code>
              {manifest.id}@{manifest.version}
            </code>{" "}
            · content <code>{manifest.content_sha256?.slice(0, 16) ?? "unverified"}…</code> · license{" "}
            {manifest.license || "unspecified"} · datasheet {stats.datasheet_present ? "present" : "not supplied"}
          </>
        }
        actions={
          <>
            <Button icon={<ArrowLeftRegular />} appearance="secondary" href="/datasets">
              All datasets
            </Button>
            <Button
              appearance="secondary"
              icon={<ArrowDownloadRegular />}
              disabled={datasetDownloading}
              title="Canonical JSON bundle for this dataset version. The CLI also exports JSONL, BEIR, CSV and Parquet."
              onClick={() => void downloadDatasetJson()}
            >
              {datasetDownloading ? "Preparing dataset JSON…" : "Download dataset JSON"}
            </Button>
            <Button
              appearance="primary"
              icon={<ArrowRightRegular />}
              iconPosition="after"
              onClick={() => {
                window.location.href = `/benchmarks?dataset=${encodeURIComponent(manifest.id)}&version=${encodeURIComponent(manifest.version)}`;
              }}
            >
              Benchmark this dataset
            </Button>
          </>
        }
      />
      <div className="stack">
        {datasetRefreshNotice}
        {datasetDownloadError ? (
          <InlineNotice intent="error" title="Dataset download failed">
            {datasetDownloadError}
          </InlineNotice>
        ) : null}
        {manifest.synthetic ? (
          <InlineNotice intent="warning" title="Synthetic benchmark suite">
            This dataset was generated to exercise retrieval, contradictions, outdated content, multilingual queries,
            filters, and permissions. It must not be used to claim real enterprise or vendor performance.
          </InlineNotice>
        ) : null}
        {!detail.validation.valid ? (
          <InlineNotice intent="error" title="Dataset validation found errors">
            {detail.validation.issue_counts.error} error(s) must be resolved before this dataset can anchor trusted
            comparisons. Open the Validation tab for details.
          </InlineNotice>
        ) : null}

        <section className="panel" aria-label="Dataset summary">
          <p className="dataset-description">{manifest.description || "No description recorded."}</p>
          <div className="dataset-summary-grid">
            <div className="mini-stat">
              <div className="mini-stat-label">Documents</div>
              <div className="mini-stat-value">{formatNumber(stats.documents)}</div>
              <div className="mini-stat-detail">{formatNumber(stats.corpus_words)} words in corpus</div>
            </div>
            <div className="mini-stat">
              <div className="mini-stat-label">Queries</div>
              <div className="mini-stat-value">{formatNumber(stats.queries)}</div>
              <div className="mini-stat-detail">{Object.keys(stats.query_languages).length} query languages</div>
            </div>
            <div className="mini-stat">
              <div className="mini-stat-label">Positive judgments</div>
              <div className="mini-stat-value">{formatNumber(positiveJudgments)}</div>
              <div className="mini-stat-detail">{formatNumber(stats.judgments)} total grades recorded</div>
            </div>
            <div className="mini-stat">
              <div className="mini-stat-label">Multi-hop queries</div>
              <div className="mini-stat-value">{formatNumber(stats.multi_hop_queries)}</div>
              <div className="mini-stat-detail">{formatNumber(stats.multi_positive_queries)} have multiple positive qrels</div>
            </div>
            <div className="mini-stat">
              <div className="mini-stat-label">Filtered queries</div>
              <div className="mini-stat-value">{formatNumber(stats.has_filters)}</div>
              <div className="mini-stat-detail">Metadata constraints must translate identically</div>
            </div>
            <div className="mini-stat">
              <div className="mini-stat-label">Access control</div>
              <div className="mini-stat-value">{stats.has_acl ? "Scoped" : "Open"}</div>
              <div className="mini-stat-detail">{stats.has_acl ? "Queries carry access contexts" : "No ACL scenarios in corpus"}</div>
            </div>
          </div>
          <div className="grid-2" style={{ marginTop: 14, gap: 20 }}>
            <div>
              <div className="form-label" style={{ marginBottom: 6 }}>
                Query language distribution
              </div>
              <LanguageBars counts={stats.query_languages} label="query" />
            </div>
            <div>
              <div className="form-label" style={{ marginBottom: 6 }}>
                Document language distribution
              </div>
              <LanguageBars counts={stats.document_languages} label="document" />
            </div>
          </div>
        </section>

        <details className="panel">
          <summary style={{ cursor: "pointer", fontWeight: 600 }}>
            Archived revision history ({historyQuery.isLoading && !historyQuery.data ? "…" : historyRevisions.length})
          </summary>
          {archivedDownloadError ? (
            <InlineNotice intent="error" title="Archived dataset download failed">
              {archivedDownloadError}
            </InlineNotice>
          ) : null}
          {historyQuery.isLoading && !historyQuery.data ? (
            <LoadingBlock label="Loading archived revisions…" />
          ) : null}
          {historyQuery.isError && historyQuery.data ? (
            <InlineNotice intent="warning" title="Dataset history refresh interrupted">
              Showing the last loaded archived revisions; a background refresh failed.{" "}
              <Button size="small" appearance="subtle" onClick={() => void historyQuery.refetch()}>
                Retry
              </Button>
            </InlineNotice>
          ) : null}
          {historyQuery.isError && !historyQuery.data ? (
            <InlineNotice intent="error" title="Could not load archived revisions">
              {formatApiError(historyQuery.error)}{" "}
              <Button size="small" appearance="subtle" onClick={() => void historyQuery.refetch()}>
                Retry
              </Button>
            </InlineNotice>
          ) : null}
          {historyQuery.data ? (
            historyRevisions.length === 0 ? (
              <p className="small muted">
                No prior revisions archived. Replacing this version with different content keeps the prior snapshot
                here.
              </p>
            ) : (
              <>
                <p className="small muted">
                  Earlier revisions retained by content SHA. Current content:{" "}
                  <code>{historyQuery.data.current_sha256 ?? "unknown"}</code>. Use the API to inspect an archived
                  bundle, or the CLI to list revisions.
                </p>
                <ul>
                  {historyRevisions.map((revision) => (
                    <li key={revision.content_sha256 ?? `${revision.id}@${revision.version}`}>
                      <code>{revision.content_sha256 ?? "unverified"}</code> · created{" "}
                      {formatDateTime(revision.created_at)}{" "}
                      <Button
                        size="small"
                        appearance="subtle"
                        icon={<ArrowDownloadRegular />}
                        disabled={!revision.content_sha256 || archivedDownloadingSha !== null}
                        onClick={() => void downloadArchivedDatasetJson(revision)}
                      >
                        {archivedDownloadingSha === revision.content_sha256
                          ? "Preparing archived JSON…"
                          : "Download archived JSON"}
                      </Button>
                    </li>
                  ))}
                </ul>
              </>
            )
          ) : null}
        </details>

        <div>
          <TabList
            className="dataset-tabs"
            selectedValue={tab}
            onTabSelect={(_, data) => setTab(data.value as DatasetTab)}
            aria-label="Dataset explorer sections"
          >
            <Tab value="queries">Queries ({queries.length})</Tab>
            <Tab value="corpus">Corpus ({detail.documents.length})</Tab>
            <Tab value="relevance">Relevance coverage</Tab>
            <Tab value="validation">
              Validation ({detail.validation.issue_counts.error + detail.validation.issue_counts.warning})
            </Tab>
          </TabList>

          {tab === "queries" ? (
            <section className="panel" aria-label="Queries">
              <div className="table-toolbar">
                <div className="table-toolbar-group">
                  <Input
                    value={querySearch}
                    onChange={(_, data) => setQuerySearch(data.value)}
                    placeholder="Search query id, text, category…"
                    aria-label="Search queries"
                    contentBefore={<SearchRegular />}
                  />
                  <select
                    className="native-select"
                    aria-label="Filter by category"
                    value={categoryFilter}
                    onChange={(event) => setCategoryFilter(event.target.value)}
                  >
                    <option value="all">All categories</option>
                    {categories.map((category) => (
                      <option key={category} value={category}>
                        {humanizeCategory(category)} ({stats.categories[category]})
                      </option>
                    ))}
                  </select>
                </div>
                <span className="table-count">
                  Showing {filteredQueries.length} of {queries.length} queries
                </span>
              </div>
              {filteredQueries.length === 0 ? (
                <EmptyBlock title="No query matches">Clear the search text or choose another category.</EmptyBlock>
              ) : (
                <div className="table-wrap">
                  <table className="data-table">
                    <caption className="sr-only">Queries in this dataset</caption>
                    <thead>
                      <tr>
                        <th scope="col">Query</th>
                        <th scope="col">Category</th>
                        <th scope="col">Language</th>
                        <th scope="col">Difficulty</th>
                        <th scope="col" className="num">
                          Relevant
                        </th>
                        <th scope="col">Constraints</th>
                      </tr>
                    </thead>
                    <tbody>
                      {filteredQueries.map((query) => {
                        const relevant = (query.relevant_documents ?? []).filter((doc) => doc.grade > 0).length;
                        return (
                          <tr key={query.id} className={selectedQueryId === query.id ? "is-selected" : undefined}>
                            <td>
                              <Button
                                appearance="subtle"
                                className="query-open-button"
                                onClick={() =>
                                  setSelectedQueryId(selectedQueryId === query.id ? null : query.id)
                                }
                                aria-expanded={selectedQueryId === query.id}
                              >
                                {query.text}
                              </Button>
                              <span className="query-id">{query.id}</span>
                            </td>
                            <td>{humanizeCategory(query.category)}</td>
                            <td>{query.language}</td>
                            <td>{humanizeToken(query.difficulty)}</td>
                            <td className="num">{relevant}</td>
                            <td>
                              <div className="row">
                                {Object.keys(query.filters).length > 0 ? <ToneBadge tone="brand">Filter</ToneBadge> : null}
                                {query.access_context ? <ToneBadge tone="warning">ACL</ToneBadge> : null}
                                {Object.keys(query.filters).length === 0 && !query.access_context ? (
                                  <span className="muted small">—</span>
                                ) : null}
                              </div>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
              {selectedQuery ? (
                <div style={{ marginTop: 12 }}>
                  <QueryDetailPanel query={selectedQuery} />
                </div>
              ) : null}
            </section>
          ) : null}

          {tab === "corpus" ? (
            <section className="panel" aria-label="Corpus">
              <div className="table-toolbar">
                <div className="table-toolbar-group">
                  <Input
                    value={docSearch}
                    onChange={(_, data) => {
                      setDocSearch(data.value);
                      setDocRenderLimit(100);
                    }}
                    placeholder="Search document title, text, or id…"
                    aria-label="Search corpus documents"
                    contentBefore={<SearchRegular />}
                  />
                </div>
                <span className="table-count">
                  Showing {Math.min(filteredDocs.length, docRenderLimit)} of {filteredDocs.length} matching documents
                </span>
              </div>
              {filteredDocs.length === 0 ? (
                <EmptyBlock title="No document matches that search">Try a different title, phrase, or document id.</EmptyBlock>
              ) : (
                <>
                  <div className="doc-list" id="corpus-document-list">
                    {filteredDocs.slice(0, docRenderLimit).map((document) => (
                      <details className="doc-row" key={document.id}>
                        <summary>
                          <span className="doc-row-title">{document.title || document.id}</span>
                          <span className="doc-row-meta">
                            {document.language} · {document.id}
                          </span>
                        </summary>
                        <div className="doc-row-body">
                          <p>{document.text}</p>
                          <div className="row" style={{ marginBottom: 7 }}>
                            {document.allowed_principals ? (
                              <ToneBadge tone="warning">
                                ACL: {document.allowed_principals.length ? document.allowed_principals.join(", ") : "no principals"}
                              </ToneBadge>
                            ) : (
                              <ToneBadge tone="success">No document ACL</ToneBadge>
                            )}
                            {document.uri ? (
                              <span className="small muted break">{document.uri}</span>
                            ) : null}
                          </div>
                          {Object.keys(document.metadata).length > 0 ? (
                            <details>
                              <summary className="small">Metadata</summary>
                              <pre className="raw-pre" style={{ maxHeight: 190 }}>
                                {JSON.stringify(document.metadata, null, 2)}
                              </pre>
                            </details>
                          ) : null}
                        </div>
                      </details>
                    ))}
                  </div>
                  {filteredDocs.length > docRenderLimit ? (
                    <div className="row" style={{ marginTop: 10, alignItems: "center" }}>
                      <Button
                        appearance="secondary"
                        aria-controls="corpus-document-list"
                        onClick={() => setDocRenderLimit((limit) => limit + 100)}
                      >
                        Show 100 more documents
                      </Button>
                      <span className="small muted">
                        {filteredDocs.length - docRenderLimit} remaining; documents render in 100-row increments.
                      </span>
                    </div>
                  ) : null}
                </>
              )}
            </section>
          ) : null}

          {tab === "relevance" ? (
            <section className="panel" aria-label="Relevance coverage">
              <div className="grid-2" style={{ marginBottom: 14, gap: 18 }}>
                <div>
                  <SectionHeader title="Grade distribution" note="Judgment grades across the whole snapshot" />
                  <div className="dataset-summary-grid" style={{ marginBottom: 0 }}>
                    {Object.entries(stats.grade_distribution)
                      .sort((a, b) => Number(a[0]) - Number(b[0]))
                      .map(([grade, count]) => (
                        <div className="mini-stat" key={grade}>
                          <div className="mini-stat-label">Grade {grade}</div>
                          <div className="mini-stat-value">{count}</div>
                          <div className="mini-stat-detail">
                            {Number(grade) === 0 ? "Explicitly non-relevant" : "Positive relevance"}
                          </div>
                        </div>
                      ))}
                  </div>
                </div>
                <div>
                  <SectionHeader title="What the grades mean" note="Conventions used by the metrics engine" />
                  <ul className="stack stack-sm" style={{ margin: 0, paddingLeft: 18 }}>
                    <li className="small">
                      Grade 0 documents are explicit non-relevant distractors. They stay in the corpus and appear in
                      unjudged/miss diagnostics.
                    </li>
                    <li className="small">Grades above 0 define relevant documents; the default threshold is grade 1.</li>
                    <li className="small">
                      nDCG uses exponential gain (2^grade − 1); retrieval metrics rank by qrels, never by provider
                      score magnitude.
                    </li>
                    <li className="small">
                      Unjudged documents are non-relevant. The report exposes unjudged top-K hit counts so missing
                      judgments are not hidden.
                    </li>
                  </ul>
                </div>
              </div>
              <div className="table-toolbar">
                <div className="table-toolbar-group">
                  <Input
                    value={judgmentSearch}
                    onChange={(_, data) => setJudgmentSearch(data.value)}
                    placeholder="Search query, text, or judged document id…"
                    aria-label="Search relevance coverage"
                    contentBefore={<SearchRegular />}
                  />
                  <Checkbox
                    checked={missingPositiveOnly}
                    onChange={(_, data) => setMissingPositiveOnly(Boolean(data.checked))}
                    label="Missing positive judgment only"
                  />
                </div>
                <span className="table-count">
                  Showing {relevanceRows.length} of {queries.length} queries
                </span>
              </div>
              {relevanceRows.length === 0 ? (
                <EmptyBlock title="No query matches these relevance filters">
                  Clear the search or missing-positive filter to inspect all ground truth.
                </EmptyBlock>
              ) : (
              <div className="table-wrap">
                <table className="data-table">
                  <caption className="sr-only">Relevance coverage by query</caption>
                  <thead>
                    <tr>
                      <th scope="col">Query</th>
                      <th scope="col" className="num">
                        Total judgments
                      </th>
                      <th scope="col" className="num">
                        Positive
                      </th>
                      <th scope="col">Judged documents (grade)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {relevanceRows.map(({ query, judgments, positive }) => {
                      return (
                        <tr key={query.id}>
                          <td>
                            <span className="small">{query.text}</span>
                            <span className="query-id">{query.id}</span>
                          </td>
                          <td className="num">{judgments.length}</td>
                          <td className="num">
                            {positive.length === 0 ? (
                              <span className="tone-warning">0 · warning</span>
                            ) : (
                              positive.length
                            )}
                          </td>
                          <td>
                            <div className="row" style={{ gap: 5 }}>
                              {judgments.length === 0 ? (
                                <span className="small muted">No judgments recorded</span>
                              ) : (
                                [...judgments]
                                  .sort(
                                    (left, right) =>
                                      right.grade - left.grade ||
                                      left.document_id.localeCompare(right.document_id),
                                  )
                                  .map((judgment) => (
                                    <ToneBadge
                                      key={judgment.document_id}
                                      tone={
                                        judgment.grade >= 2
                                          ? "success"
                                          : judgment.grade > 0
                                            ? "brand"
                                            : "neutral"
                                      }
                                    >
                                      {judgment.document_id} · g{judgment.grade}
                                      {judgment.grade === 0 ? " · non-relevant" : ""}
                                    </ToneBadge>
                                  ))
                              )}
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              )}
            </section>
          ) : null}

          {tab === "validation" ? (
            <section className="panel" aria-label="Validation report">
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
                <div>
                  <SectionHeader title="Validation report" note="Checks: duplicate ids, qrels integrity, empty text, ACL/qrel consistency" />
                </div>
                <ToneBadge tone={detail.validation.valid ? "success" : "danger"}>
                  {detail.validation.valid ? "Valid" : "Validation failed"}
                </ToneBadge>
              </div>
              <div className="row" style={{ marginBottom: 12 }}>
                <ToneBadge tone="danger">{detail.validation.issue_counts.error ?? 0} errors</ToneBadge>
                <ToneBadge tone="warning">{detail.validation.issue_counts.warning ?? 0} warnings</ToneBadge>
                <ToneBadge tone="brand">{detail.validation.issue_counts.info ?? 0} information</ToneBadge>
              </div>
              {detail.validation.issues.length === 0 ? (
                <EmptyBlock title="No validation issues recorded">The checks returned no findings.</EmptyBlock>
              ) : (
                <ul className="issue-list">
                  {detail.validation.issues.map((issue, index) => (
                    <li className="issue-row" key={`${issue.code}-${issue.record_id ?? index}`}>
                      <div>
                        <ToneBadge tone={severityTone(issue.severity)}>{issue.severity}</ToneBadge>
                      </div>
                      <div>
                        {issue.record_id ? <code>{issue.record_id}</code> : null}
                        <strong>{issue.code}</strong>
                        <div className="small muted">{issue.message}</div>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
              <p className="small muted" style={{ marginTop: 12, marginBottom: 0 }}>
                Synthetic data is labelled as information, not an error. A valid dataset may still have zero-relevant
                queries warned above; those queries cannot produce a defined recall or nDCG value.
              </p>
            </section>
          ) : null}
        </div>
      </div>
    </>
  );
}
