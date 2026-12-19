import {
  Button,
  Input,
  Switch,
  Tab,
  TabList,
} from "@fluentui/react-components";
import {
  ArrowLeftRegular,
  ArrowRightRegular,
  CheckmarkRegular,
  PlayCircleRegular,
  SearchRegular,
} from "@fluentui/react-icons";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { api, formatApiError } from "../api/client";
import type {
  BenchmarkPayload,
  DatasetSummary,
  ProviderDefinition,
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
  formatNumber,
  formatPercent,
  humanizeCategory,
  humanizeToken,
  providerCapabilitySummary,
} from "../lib/format";

const STEPS = [
  { title: "Dataset", hint: "Choose the frozen questions and corpus" },
  { title: "Providers", hint: "Choose retrieval systems to compare" },
  { title: "Retrieval", hint: "Set top-K and inspect limits" },
  { title: "Metrics", hint: "Review what is measured — and what is not" },
  { title: "Execution", hint: "Name, concurrency, checkpoints, bootstrap" },
  { title: "Review & run", hint: "Preflight comparability, then start" },
] as const;

const METRIC_CATALOG = [
  ["Precision@K", "Relevant documents in top K divided by K."],
  ["Recall@K", "Relevant documents found divided by all judged relevant documents for the query."],
  ["Hit Rate@K", "Whether at least one judged relevant document appears in top K."],
  ["MRR@K", "Reciprocal rank of the first judged relevant document."],
  ["MAP@K", "Mean of precision@i at relevant ranks, divided by min(R, K)."],
  ["nDCG@K", "Exponential gain (2^grade − 1) with log2(rank + 1) discount and an ideal ranking from qrels."],
  ["Coverage (micro)", "Union of relevant documents retrieved divided by the union of judged relevant documents."],
  ["Duplicate rate", "Duplicate mapped hits divided by returned hits; lower is better."],
  ["Missing-source rate", "Hits with neither a resolved corpus document nor a source URL divided by returned hits; lower is better."],
];

function datasetKey(dataset: DatasetSummary): string {
  return `${dataset.manifest.id}@${dataset.manifest.version}`;
}

function parseInteger(value: string, min: number, max: number): number | null {
  if (!/^\d+$/.test(value.trim())) return null;
  const parsed = Number(value);
  if (!Number.isSafeInteger(parsed) || parsed < min || parsed > max) return null;
  return parsed;
}

function DatasetOption({
  dataset,
  selected,
  onSelect,
}: {
  dataset: DatasetSummary;
  selected: boolean;
  onSelect: () => void;
}) {
  return (
    <label className={`selection-card ${selected ? "is-selected" : ""}`}>
      <input type="radio" name="dataset" checked={selected} onChange={onSelect} value={datasetKey(dataset)} />
      <span className="selection-card-copy">
        <span className="selection-card-title">
          {dataset.manifest.name}
          {dataset.manifest.synthetic ? <ToneBadge tone="warning">Synthetic</ToneBadge> : null}
        </span>
        <span className="selection-card-desc">{dataset.manifest.description || "No dataset description recorded."}</span>
        <span className="selection-card-meta">
          <span>
            {dataset.manifest.id}@{dataset.manifest.version}
          </span>
          <span>{formatNumber(dataset.stats.documents)} documents</span>
          <span>{formatNumber(dataset.stats.queries)} queries</span>
          <span>{formatNumber(dataset.stats.judgments)} judgments</span>
          <span>{dataset.stats.multi_hop_queries} multi-hop</span>
        </span>
      </span>
    </label>
  );
}

function ProviderOption({
  provider,
  selected,
  onToggle,
}: {
  provider: ProviderDefinition;
  selected: boolean;
  onToggle: (checked: boolean) => void;
}) {
  return (
    <label className={`selection-card ${selected ? "is-selected" : ""}`}>
      <input type="checkbox" checked={selected} onChange={(event) => onToggle(event.target.checked)} />
      <span className="selection-card-copy">
        <span className="selection-card-title">
          {provider.name}
          <ToneBadge tone={provider.runnable_now ? "success" : "neutral"}>
            {provider.runnable_now ? "Runnable now" : "Setup required"}
          </ToneBadge>
          {!provider.live_verified ? <ToneBadge tone="warning">Live tenant unverified</ToneBadge> : null}
        </span>
        <span className="selection-card-desc">{provider.short_description}</span>
        <span className="selection-card-meta">
          <span>{provider.key}</span>
          <span>{provider.execution_modes.map(executionModeLabel).join(" / ")}</span>
          <span>{providerCapabilitySummary(provider)}</span>
          {provider.capabilities.max_top_k ? <span>max top-{provider.capabilities.max_top_k}</span> : null}
        </span>
      </span>
    </label>
  );
}

export function BenchmarkBuilderPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [step, setStep] = useState(0);
  const [selectedDatasetKey, setSelectedDatasetKey] = useState<string | null>(null);
  const [selectedProviders, setSelectedProviders] = useState<string[] | null>(null);
  const [kInput, setKInput] = useState("5");
  const [concurrencyInput, setConcurrencyInput] = useState("2");
  const [bootstrapInput, setBootstrapInput] = useState("500");
  const [name, setName] = useState("");
  const [storeRaw, setStoreRaw] = useState<boolean | null>(null);
  const editedFieldsRef = useRef({ k: false, concurrency: false, bootstrap: false, storeRaw: false });

  const datasetsQuery = useQuery({
    queryKey: ["datasets"],
    queryFn: ({ signal }) => api.datasets(signal),
  });
  const providersQuery = useQuery({
    queryKey: ["providers"],
    queryFn: ({ signal }) => api.providers(signal),
  });
  const overviewQuery = useQuery({
    queryKey: ["overview"],
    queryFn: ({ signal }) => api.overview(signal),
  });

  const datasets = useMemo(
    () => datasetsQuery.data?.datasets ?? [],
    [datasetsQuery.data],
  );
  const providers = useMemo(
    () => providersQuery.data?.providers ?? [],
    [providersQuery.data],
  );

  useEffect(() => {
    if (!datasets.length || selectedDatasetKey) return;
    const requested = searchParams.get("dataset");
    const requestedVersion = searchParams.get("version");
    const match = datasets.find(
      (dataset) =>
        dataset.manifest.id === requested &&
        (!requestedVersion || dataset.manifest.version === requestedVersion),
    );
    setSelectedDatasetKey(datasetKey(match ?? datasets[0]));
  }, [datasets, selectedDatasetKey, searchParams]);

  useEffect(() => {
    if (!providers.length || selectedProviders !== null) return;
    const requested = searchParams
      .get("providers")
      ?.split(",")
      .map((value) => value.trim())
      .filter(Boolean);
    const preferred = requested?.filter((key) => providers.some((provider) => provider.key === key));
    if (preferred && preferred.length > 0) {
      setSelectedProviders(preferred);
    } else if (providers.some((provider) => provider.key === "local-bm25") && providers.some((provider) => provider.key === "local-hybrid")) {
      setSelectedProviders(["local-bm25", "local-hybrid"]);
    } else {
      setSelectedProviders([providers[0].key]);
    }
  }, [providers, searchParams, selectedProviders]);

  useEffect(() => {
    const overview = overviewQuery.data;
    if (!overview) return;
    // Workspace defaults may arrive after the user has already started editing
    // (the overview endpoint reads run history). Apply them only to fields the
    // user has not touched so a late response never overwrites their input.
    const edited = editedFieldsRef.current;
    if (!edited.k) setKInput(String(overview.defaults.k));
    if (!edited.concurrency) setConcurrencyInput(String(overview.defaults.concurrency));
    if (!edited.bootstrap) setBootstrapInput(String(overview.defaults.bootstrap_samples));
    if (!edited.storeRaw) setStoreRaw(overview.privacy.store_raw_responses);
  }, [overviewQuery.data]);

  const selectedDataset = datasets.find((dataset) => datasetKey(dataset) === selectedDatasetKey) ?? null;
  const selectedProviderKeys = selectedProviders ?? [];
  const selectedDefinitions = providers.filter((provider) => selectedProviderKeys.includes(provider.key));
  const k = parseInteger(kInput, 1, 1000);
  const concurrency = parseInteger(concurrencyInput, 1, 32);
  const bootstrapSamples = parseInteger(bootstrapInput, 0, 20000);
  const kError = k === null ? "Enter a whole number from 1 to 1000." : null;
  const concurrencyError = concurrency === null ? "Enter a whole number from 1 to 32." : null;
  const bootstrapError = bootstrapSamples === null ? "Enter a whole number from 0 to 20,000." : null;
  const providersError = selectedDefinitions.length === 0 ? "Select at least one provider." : null;
  const payload = useMemo<BenchmarkPayload | null>(() => {
    if (!selectedDataset || selectedDefinitions.length === 0 || k === null || concurrency === null || bootstrapSamples === null) {
      return null;
    }
    return {
      dataset_id: selectedDataset.manifest.id,
      dataset_version: selectedDataset.manifest.version,
      name: name.trim() || `${selectedDataset.manifest.name} · UI benchmark`,
      k,
      concurrency,
      bootstrap_samples: bootstrapSamples,
      // Until the workspace privacy default is known (or the user toggles the
      // switch), omit the field so the engine applies its configured default
      // instead of the UI forcing raw-response retention on.
      ...(storeRaw !== null ? { store_raw_responses: storeRaw } : {}),
      providers: selectedDefinitions.map((provider) => ({
        provider: provider.key,
        id: provider.key,
        name: provider.name,
        execution_mode: provider.family === "custom-rag" ? "local" : "live",
      })),
    };
  }, [bootstrapSamples, concurrency, k, name, selectedDataset, selectedDefinitions, storeRaw]);

  const preflightQuery = useQuery({
    queryKey: ["preflight", payload],
    queryFn: ({ signal }) => api.preflight(payload as BenchmarkPayload, signal),
    enabled: step === 5 && payload !== null,
    retry: false,
    staleTime: 0,
    gcTime: 0,
  });

  const startMutation = useMutation({
    mutationFn: (request: BenchmarkPayload) => api.startBenchmark(request),
    onSuccess: (result) => {
      navigate(`/runs/${result.run_id}`);
    },
  });

  const tooLargeK = selectedDefinitions
    .filter((provider) => provider.capabilities.max_top_k !== null && k !== null && k > provider.capabilities.max_top_k)
    .map((provider) => `${provider.name} documents a maximum of top-${provider.capabilities.max_top_k}`);
  const datasetBlocked = selectedDataset !== null && !selectedDataset.manifest.synthetic
    ? null
    : null;

  const canAdvance =
    step === 0
      ? Boolean(selectedDataset)
      : step === 1
        ? !providersError
        : step === 2
          ? k !== null
          : step === 4
            ? concurrency !== null && bootstrapSamples !== null
            : step < 5;

  function handleProviderToggle(key: string, checked: boolean) {
    setSelectedProviders((current) => {
      const existing = current ?? [];
      return checked ? [...new Set([...existing, key])] : existing.filter((value) => value !== key);
    });
  }

  function goNext() {
    if (step === 2 && tooLargeK.length > 0) {
      // Allow the user to reach preflight, where the blocking reasons are
      // explained with their remediation rather than silently clamping K.
    }
    setStep((current) => Math.min(5, current + 1));
  }

  const header = (
    <PageHeader
      eyebrow="Guided workflow"
      title="Benchmark Builder"
      subtitle="Define one frozen benchmark, make comparability explicit, and checkpoint every provider call locally."
      actions={
        <Button appearance="secondary" onClick={() => navigate("/runs")}>
          View runs
        </Button>
      }
    />
  );

  if (datasetsQuery.isLoading || providersQuery.isLoading) {
    return (
      <>
        {header}
        <LoadingBlock label="Loading datasets and provider declarations…" />
      </>
    );
  }
  if ((datasetsQuery.isError && !datasetsQuery.data) || (providersQuery.isError && !providersQuery.data)) {
    return (
      <>
        {header}
        <ErrorBlock
          message={formatApiError(datasetsQuery.error ?? providersQuery.error)}
          onRetry={() => {
            void datasetsQuery.refetch();
            void providersQuery.refetch();
          }}
        />
      </>
    );
  }
  const metadataRefreshNotice = datasetsQuery.isError || providersQuery.isError ? (
    <InlineNotice intent="warning" title="Builder metadata refresh interrupted">
      Showing the last loaded datasets and provider declarations; a background refresh failed.{" "}
      <Button
        size="small"
        appearance="subtle"
        onClick={() => {
          void datasetsQuery.refetch();
          void providersQuery.refetch();
        }}
      >
        Retry
      </Button>
    </InlineNotice>
  ) : null;
  if (datasets.length === 0) {
    return (
      <>
        {header}
        {metadataRefreshNotice}
        <div className="panel">
          <EmptyBlock icon={<SearchRegular />} title="No dataset is available to benchmark">
            Run <code>copilot-rag-benchmark init --demo</code> (or import a dataset with{" "}
            <code>copilot-rag-benchmark datasets import</code>) in the workspace, then reload.
          </EmptyBlock>
        </div>
      </>
    );
  }

  const selectedProviderName = selectedDefinitions.map((provider) => provider.name).join(" + ");
  const preflight = preflightQuery.data?.preflight;
  const advisories = preflightQuery.data?.advisories ?? [];
  const canStart = Boolean(payload && preflight?.can_run && !startMutation.isPending);

  return (
    <>
      {header}
      {metadataRefreshNotice}
      <div className="builder-layout">
        <aside className="panel" aria-label="Benchmark steps">
          <SectionHeader title="Steps" note="Nothing runs until the final review" />
          <ol className="stepper">
            {STEPS.map((item, index) => (
              <li key={item.title}>
                <button
                  type="button"
                  className={`step-button ${index < step ? "is-done" : ""}`}
                  aria-current={index === step ? "step" : undefined}
                  onClick={() => setStep(index)}
                  disabled={index === 5 && payload === null}
                >
                  <span className="step-index" aria-hidden>
                    {index < step ? <CheckmarkRegular /> : index + 1}
                  </span>
                  <span>
                    <span className="step-name">{item.title}</span>
                    <span className="step-hint setup-step-hint">{item.hint}</span>
                  </span>
                </button>
              </li>
            ))}
          </ol>
          <div className="panel panel-muted" style={{ marginTop: 14, padding: "10px 12px" }}>
            <div className="small">
              <strong>Scientific guardrail.</strong> The engine refuses unexpressible filters and withholds provider
              rankings when result units, corpus binding, access context, K, or fixtures make the comparison invalid.
            </div>
          </div>
        </aside>

        <section className="panel builder-panel" aria-label="Benchmark configuration">
          {step === 0 ? (
            <>
              <h2 className="builder-step-title">1. Select a dataset</h2>
              <p className="builder-step-description">
                One run uses one immutable dataset snapshot — the same queries, corpus, qrels, filters, and access
                contexts for every selected provider.
              </p>
              <div className="selection-grid" role="radiogroup" aria-label="Available datasets">
                {datasets.map((dataset) => (
                  <DatasetOption
                    key={datasetKey(dataset)}
                    dataset={dataset}
                    selected={datasetKey(dataset) === selectedDatasetKey}
                    onSelect={() => setSelectedDatasetKey(datasetKey(dataset))}
                  />
                ))}
              </div>
              {selectedDataset ? (
                <div className="panel panel-muted" style={{ marginTop: 14 }}>
                  <div className="row" style={{ marginBottom: 8 }}>
                    <strong>{selectedDataset.manifest.name}</strong>
                    <code>{datasetKey(selectedDataset)}</code>
                    {selectedDataset.manifest.synthetic ? <ToneBadge tone="warning">Synthetic · not enterprise evidence</ToneBadge> : null}
                  </div>
                  <div className="row" style={{ marginBottom: 8 }}>
                    {Object.entries(selectedDataset.stats.categories).map(([category, count]) => (
                      <ToneBadge tone="neutral" key={category}>
                        {humanizeCategory(category)} · {count}
                      </ToneBadge>
                    ))}
                  </div>
                  <p className="small muted" style={{ marginBottom: 0 }}>
                    {formatNumber(selectedDataset.stats.documents)} documents · {formatNumber(selectedDataset.stats.queries)} queries ·{" "}
                    {formatNumber(selectedDataset.stats.judgments)} judgments · {formatNumber(selectedDataset.stats.multi_hop_queries)} multi-hop ·{" "}
                    {selectedDataset.stats.has_filters} filtered · {selectedDataset.stats.has_acl ? "ACL-scoped" : "no ACL"}
                  </p>
                </div>
              ) : null}
            </>
          ) : null}

          {step === 1 ? (
            <>
              <h2 className="builder-step-title">2. Select providers</h2>
              <p className="builder-step-description">
                Select at least one retriever. Local baselines are executable immediately. Microsoft adapters default to
                live execution and need delegated credentials; without them, preflight will warn and API calls will fail
                honestly instead of fabricating evidence.
              </p>
              <div className="selection-grid">
                {providers.map((provider) => (
                  <ProviderOption
                    key={provider.key}
                    provider={provider}
                    selected={selectedProviderKeys.includes(provider.key)}
                    onToggle={(checked) => handleProviderToggle(provider.key, checked)}
                  />
                ))}
              </div>
              {providersError ? <InlineNotice intent="error" title="Provider selection required">{providersError}</InlineNotice> : null}
              <div style={{ marginTop: 12 }} className="small muted">
                <strong>Result-unit disclosure:</strong> Work IQ retrieve returns grounding passages; document-level qrels
                cannot establish passage-level correctness. Preflight will withhold rankings for mixed units.
              </div>
            </>
          ) : null}

          {step === 2 ? (
            <>
              <h2 className="builder-step-title">3. Retrieval and result limit</h2>
              <p className="builder-step-description">
                Top-K is shared by every provider in the run. Don’t silently clamp a provider below K: if a documented
                limit is smaller, preflight blocks the run and explains how to proceed.
              </p>
              <div className="field-grid" style={{ maxWidth: 560 }}>
                <div className="form-field">
                  <label htmlFor="builder-k">Top-K</label>
                  <Input
                    id="builder-k"
                    type="number"
                    min={1}
                    max={1000}
                    value={kInput}
                    onChange={(_, data) => {
                      editedFieldsRef.current.k = true;
                      setKInput(data.value);
                    }}
                    aria-invalid={Boolean(kError)}
                    aria-describedby={kError ? "builder-k-error" : "builder-k-hint"}
                  />
                  {kError ? (
                    <p className="form-hint" id="builder-k-error" style={{ color: "var(--colorPaletteRedForeground1)" }}>
                      {kError}
                    </p>
                  ) : (
                    <p className="form-hint" id="builder-k-hint">
                      The same K is used for every provider and recorded in the run manifest. Metrics use the key suffix.
                    </p>
                  )}
                </div>
              </div>
              <div style={{ marginTop: 14 }}>
                <div className="form-label" style={{ marginBottom: 6 }}>
                  Declared limits for your selection
                </div>
                <ul className="issue-list">
                  {selectedDefinitions.map((provider) => (
                    <li className="issue-row" key={provider.key}>
                      <div>
                        <ToneBadge tone={provider.capabilities.max_top_k === null ? "neutral" : "brand"}>
                          {provider.capabilities.max_top_k === null ? "not documented" : `top-${provider.capabilities.max_top_k}`}
                        </ToneBadge>
                      </div>
                      <div>
                        <strong>{provider.name}</strong>
                        <span className="small muted"> · {provider.capabilities.result_unit} results · {providerCapabilitySummary(provider)}</span>
                      </div>
                    </li>
                  ))}
                </ul>
              </div>
              {tooLargeK.length > 0 ? (
                <div style={{ marginTop: 12 }}>
                  <InlineNotice intent="warning" title="Requested K exceeds a documented provider limit">
                    {tooLargeK.join("; ")}. Preflight will block this request until you lower K or deselect the limited
                    provider.
                  </InlineNotice>
                </div>
              ) : null}
            </>
          ) : null}

          {step === 3 ? (
            <>
              <h2 className="builder-step-title">4. Evaluation metrics</h2>
              <p className="builder-step-description">
                This v0.1 run computes the deterministic retrieval metrics below for every completed query and provider.
                They are always reported together with valid n, missing values, and bootstrap intervals.
              </p>
              <ul className="metric-catalog">
                {METRIC_CATALOG.map(([metricName, description]) => (
                  <li className="metric-catalog-item" key={metricName}>
                    <span className="metric-catalog-name">{metricName}</span>
                    <p className="metric-catalog-note">{description}</p>
                  </li>
                ))}
              </ul>
              <div style={{ marginTop: 14 }}>
                <InlineNotice intent="info" title="Grounded-answer metrics are not part of this run">
                  This retrieval run does not measure generated-answer quality. The Evaluation Lab separately accepts
                  imported answer artifacts for deterministic citation and reference checks, and—when workspace
                  privacy permits—offers separately consented external LLM generation and uncalibrated LLM-judge
                  estimates. Those estimates do not change this run's retrieval metrics.
                </InlineNotice>
              </div>
              <div style={{ marginTop: 12 }}>
                <Button appearance="subtle" onClick={() => navigate("/lab")}>
                  Open Evaluation Lab
                </Button>
              </div>
            </>
          ) : null}

          {step === 4 ? (
            <>
              <h2 className="builder-step-title">5. Execution and evidence capture</h2>
              <p className="builder-step-description">
                Every query/provider pair is checkpointed in local SQLite. Concurrency is bounded; transient errors are
                retried only when the adapter marks them retryable, honoring Retry-After for throttling.
              </p>
              <div className="field-grid">
                <div className="form-field">
                  <label htmlFor="builder-name">Run name (optional)</label>
                  <Input
                    id="builder-name"
                    value={name}
                    onChange={(_, data) => setName(data.value)}
                    placeholder={`${selectedDataset?.manifest.name ?? "Dataset"} · UI benchmark`}
                  />
                  <p className="form-hint">Stored verbatim in the run manifest, report title, and Compare labels.</p>
                </div>
                <div className="form-field">
                  <label htmlFor="builder-concurrency">Concurrent provider calls</label>
                  <Input
                    id="builder-concurrency"
                    type="number"
                    min={1}
                    max={32}
                    value={concurrencyInput}
                    onChange={(_, data) => {
                      editedFieldsRef.current.concurrency = true;
                      setConcurrencyInput(data.value);
                    }}
                    aria-invalid={Boolean(concurrencyError)}
                  />
                  {concurrencyError ? (
                    <p className="form-hint" style={{ color: "var(--colorPaletteRedForeground1)" }}>
                      {concurrencyError}
                    </p>
                  ) : (
                    <p className="form-hint">1–32. Keep live-provider concurrency low and respect tenant throttling.</p>
                  )}
                </div>
                <div className="form-field">
                  <label htmlFor="builder-bootstrap">Bootstrap resamples</label>
                  <Input
                    id="builder-bootstrap"
                    type="number"
                    min={0}
                    max={20000}
                    value={bootstrapInput}
                    onChange={(_, data) => {
                      editedFieldsRef.current.bootstrap = true;
                      setBootstrapInput(data.value);
                    }}
                    aria-invalid={Boolean(bootstrapError)}
                  />
                  {bootstrapError ? (
                    <p className="form-hint" style={{ color: "var(--colorPaletteRedForeground1)" }}>
                      {bootstrapError}
                    </p>
                  ) : (
                    <p className="form-hint">0 disables intervals. Seeded PRNG; 500–2000 is typical. Intervals cover query sampling only.</p>
                  )}
                </div>
              </div>
              <div className="settings-row" style={{ marginTop: 14 }}>
                <div>
                  <div className="settings-row-title">Retain raw provider responses locally</div>
                  <p className="settings-row-desc">
                    Checkpoints full raw responses in the local workspace for Query Inspector and adapter debugging.
                    They are omitted from exported reports by default. Disabling makes raw diagnosis unavailable.
                  </p>
                  {storeRaw === null && overviewQuery.isPending ? (
                    <p className="form-hint">Loading the workspace privacy default…</p>
                  ) : storeRaw === null ? (
                    <p className="form-hint">
                      Workspace default unavailable. This setting is omitted so the local engine applies its configured
                      default unless you toggle it here.
                    </p>
                  ) : null}
                </div>
                <div className="settings-control">
                  <Switch
                    checked={storeRaw ?? false}
                    disabled={storeRaw === null && overviewQuery.isPending}
                    onChange={(_, data) => {
                      editedFieldsRef.current.storeRaw = true;
                      setStoreRaw(data.checked);
                    }}
                    aria-label="Retain raw provider responses locally"
                  />
                </div>
              </div>
              <div className="panel panel-muted" style={{ marginTop: 14 }}>
                <div className="key-value-grid">
                  <div className="key-value">
                    <dt>Seed</dt>
                    <dd>20260717</dd>
                  </div>
                  <div className="key-value">
                    <dt>Relevance threshold</dt>
                    <dd>grade ≥ 1</dd>
                  </div>
                  <div className="key-value">
                    <dt>Unjudged documents</dt>
                    <dd>non-relevant</dd>
                  </div>
                  <div className="key-value">
                    <dt>Timeout / retries</dt>
                    <dd>30 s · workspace default</dd>
                  </div>
                </div>
              </div>
            </>
          ) : null}

          {step === 5 ? (
            <>
              <h2 className="builder-step-title">6. Review comparability and run</h2>
              <p className="builder-step-description">
                This is the last chance to change the snapshot. The same preflight checks are stored with the run; if a
                check blocks rankings, the results remain diagnostic only.
              </p>
              <div className="review-summary">
                <div className="mini-stat">
                  <div className="mini-stat-label">Dataset</div>
                  <div className="mini-stat-value" style={{ fontSize: 14, lineHeight: "20px" }}>
                    {selectedDataset?.manifest.name ?? "—"}
                  </div>
                  <div className="mini-stat-detail">{selectedDatasetKey ?? "not selected"}</div>
                </div>
                <div className="mini-stat">
                  <div className="mini-stat-label">Providers</div>
                  <div className="mini-stat-value">{selectedDefinitions.length}</div>
                  <div className="mini-stat-detail">{selectedProviderName || "none selected"}</div>
                </div>
                <div className="mini-stat">
                  <div className="mini-stat-label">Top-K</div>
                  <div className="mini-stat-value">{k ?? "—"}</div>
                  <div className="mini-stat-detail">Shared limit for every provider</div>
                </div>
                <div className="mini-stat">
                  <div className="mini-stat-label">Planned calls</div>
                  <div className="mini-stat-value">{preflightQuery.data?.preflight.expected_calls ?? "—"}</div>
                  <div className="mini-stat-detail">Queries × selected providers</div>
                </div>
              </div>

              {selectedDataset?.manifest.synthetic ? (
                <div style={{ marginBottom: 12 }}>
                  <InlineNotice intent="warning" title="Synthetic dataset">
                    This run validates benchmark machinery and regression behavior. It is not evidence of real enterprise
                    or vendor retrieval quality.
                  </InlineNotice>
                </div>
              ) : null}

              {payload === null ? (
                <InlineNotice intent="error" title="Configuration is incomplete">
                  Go back and resolve the validation messages before running a preflight.
                </InlineNotice>
              ) : preflightQuery.isLoading ? (
                <LoadingBlock label="Running comparability and capability checks…" />
              ) : preflightQuery.isError ? (
                <ErrorBlock
                  title="Preflight could not complete"
                  message={formatApiError(preflightQuery.error)}
                  onRetry={() => void preflightQuery.refetch()}
                />
              ) : !preflight ? (
                <InlineNotice intent="error" title="Preflight returned no result">
                  Go back and rerun the review.
                </InlineNotice>
              ) : (
                <>
                  {preflight.comparability ? <ComparabilityPanel report={preflight.comparability} headingLevel="h3" /> : null}
                  {!preflight.can_run ? (
                    <div style={{ marginTop: 12 }}>
                      <InlineNotice intent="error" title="The benchmark cannot start with this configuration">
                        <ul style={{ margin: "4px 0 0", paddingLeft: 20 }}>
                          {preflight.blocking_reasons.map((reason) => (
                            <li key={reason}>{reason}</li>
                          ))}
                        </ul>
                        Go back to Providers or Retrieval, or use a dataset whose queries every selected provider can
                        filter correctly.
                      </InlineNotice>
                    </div>
                  ) : null}
                  {advisories.length > 0 ? (
                    <div style={{ marginTop: 12 }}>
                      <InlineNotice intent="warning" title="Readiness advisories (no live calls made yet)">
                        <ul style={{ margin: "4px 0 0", paddingLeft: 20 }}>
                          {advisories.map((advisory) => (
                            <li key={advisory}>{advisory}</li>
                          ))}
                        </ul>
                      </InlineNotice>
                    </div>
                  ) : null}
                  <div style={{ marginTop: 12 }}>
                    <div className="form-label" style={{ marginBottom: 5 }}>
                      Selected providers
                    </div>
                    <ul className="issue-list">
                      {preflight.providers.map((provider) => (
                        <li className="issue-row" key={provider.id}>
                          <div>
                            <ToneBadge tone={provider.execution_mode === "local" ? "success" : provider.execution_mode === "fixture" ? "warning" : "brand"}>
                              {executionModeLabel(provider.execution_mode)}
                            </ToneBadge>
                          </div>
                          <div>
                            <strong>{provider.name}</strong>
                            <code>{provider.provider} · {providerResultSummary(provider)}</code>
                          </div>
                        </li>
                      ))}
                    </ul>
                  </div>
                </>
              )}
              {startMutation.isError ? (
                <div style={{ marginTop: 12 }}>
                  <InlineNotice intent="error" title="The benchmark was not started">
                    {formatApiError(startMutation.error)}
                  </InlineNotice>
                </div>
              ) : null}
            </>
          ) : null}

          <div className="builder-footer">
            <div className="builder-footer-group">
              <Button
                appearance="secondary"
                icon={<ArrowLeftRegular />}
                onClick={() => setStep((current) => Math.max(0, current - 1))}
                disabled={step === 0 || startMutation.isPending}
              >
                Back
              </Button>
              <span className="small muted">
                Step {step + 1} of {STEPS.length} · {STEPS[step].title}
              </span>
            </div>
            <div className="builder-footer-group">
              {step < 5 ? (
                <Button
                  appearance="primary"
                  icon={<ArrowRightRegular />}
                  iconPosition="after"
                  onClick={goNext}
                  disabled={!canAdvance}
                >
                  Continue
                </Button>
              ) : (
                <Button
                  appearance="primary"
                  icon={<PlayCircleRegular />}
                  onClick={() => {
                    if (payload) startMutation.mutate(payload);
                  }}
                  disabled={!canStart || !preflightQuery.data?.preflight.can_run}
                >
                  {startMutation.isPending ? "Starting…" : "Start benchmark"}
                </Button>
              )}
            </div>
          </div>
        </section>
      </div>
    </>
  );
}

function providerResultSummary(provider: {
  capabilities: {
    result_unit: string;
    ranking_policy: string;
  };
}): string {
  const caps = provider.capabilities;
  return `${caps.result_unit} results · ${
    caps.ranking_policy === "score_desc_derived"
      ? "derived score-descending order"
      : caps.ranking_policy === "provider_order"
        ? "provider order"
        : "unranked"
  }`;
}
