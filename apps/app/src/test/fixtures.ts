import type {
  ComparabilityReport,
  CompareResponse,
  CompareSide,
  DatasetSummary,
  MetricSummary,
  ProviderCapabilities,
  ProviderDefinition,
  ProviderSummary,
  QueryDetail,
  QueryDetailProvider,
  QueryMatrixRow,
  RunDetail,
  RunListItem,
  RunStatus,
} from "../api/types";

const CREATED = "2026-01-01T10:00:00Z";

export function makeMetric(overrides: Partial<MetricSummary> = {}): MetricSummary {
  return {
    key: "ndcg@5",
    name: "ndcg",
    value: 0.8,
    mean: 0.8,
    ci_low: 0.7,
    ci_high: 0.9,
    n: 27,
    missing: 0,
    unit: "0–1",
    definition: "Exponential-gain nDCG@K.",
    higher_is_better: true,
    ...overrides,
  };
}

export function makeCapabilities(overrides: Partial<ProviderCapabilities> = {}): ProviderCapabilities {
  const providerId = overrides.provider_id ?? "local-bm25";
  return {
    provider_id: providerId,
    display_name: overrides.display_name ?? "BM25 baseline",
    family: overrides.family ?? "custom-rag",
    description: "Local baseline provider.",
    document_retrieval: true,
    passage_retrieval: false,
    metadata_filters: true,
    filter_description: "Metadata filters are applied in-process.",
    pagination: false,
    relevance_scores: true,
    score_semantics: "Provider-local diagnostics.",
    citations: true,
    permission_trimming: "local",
    cost_metadata: false,
    freshness_metadata: false,
    streaming: false,
    max_top_k: 100,
    result_unit: "document",
    ranking_policy: "score_desc_derived",
    auth_requirements: "None.",
    licensing: "MIT.",
    maturity: "reference",
    live_verified: true,
    notes: [],
    ...overrides,
  };
}

export function makeProviderDefinition(overrides: Partial<ProviderDefinition> = {}): ProviderDefinition {
  const key = overrides.key ?? "local-bm25";
  const name = overrides.name ?? "BM25 baseline";
  return {
    key,
    name,
    family: "custom-rag",
    short_description: "Dependency-free lexical retrieval.",
    default_settings: {},
    execution_modes: ["local"],
    requires: "none",
    cost_summary: "Local compute only.",
    limits: [],
    docs_url: "https://example.test/docs",
    live_verified: true,
    runnable_now: true,
    credential_env: null,
    credential_present: null,
    capabilities: makeCapabilities({ provider_id: key, display_name: name }),
    ...overrides,
  };
}

export function makeDatasetSummary(
  overrides: { id?: string; version?: string; name?: string; synthetic?: boolean } = {},
): DatasetSummary {
  const id = overrides.id ?? "synthetic-enterprise";
  const version = overrides.version ?? "1.0.0";
  const name = overrides.name ?? "Synthetic Enterprise Retrieval Suite";
  const synthetic = overrides.synthetic ?? true;
  return {
    manifest: {
      schema_version: "1.0",
      id,
      version,
      name,
      description: "Small deterministic fixture dataset.",
      synthetic,
      license: "MIT",
      created_at: CREATED,
      corpus_version: "1",
      languages: ["en"],
      tags: ["fixture"],
      source: null,
      content_sha256: "abc123",
      metadata: {},
    },
    stats: {
      documents: 2,
      queries: 2,
      judgments: 2,
      positive_judgments: 2,
      multi_positive_queries: 0,
      multi_hop_queries: 0,
      synthetic,
      document_languages: { en: 2 },
      query_languages: { en: 2 },
      categories: { policy: 2 },
      difficulties: { easy: 2 },
      grade_distribution: { 1: 2 },
      has_acl: false,
      has_filters: 0,
      corpus_words: 20,
      datasheet_present: false,
    },
  };
}

export function makeRunListItem(overrides: Partial<RunListItem> = {}): RunListItem {
  const completed = overrides.completed_items ?? 54;
  const failed = overrides.failed_items ?? 0;
  return {
    id: "run_1",
    name: "UI benchmark",
    status: "completed",
    created_at: CREATED,
    started_at: CREATED,
    finished_at: CREATED,
    updated_at: CREATED,
    total_items: 54,
    completed_items: completed,
    failed_items: failed,
    progress: completed / 54,
    mean_latency_ms: 12,
    dataset_id: "synthetic-enterprise",
    dataset_version: "1.0.0",
    dataset_sha256: "fixture-dataset-sha256",
    k: 5,
    providers: [
      { id: "local-bm25", name: "BM25 baseline", provider: "local-bm25" },
      { id: "local-hybrid", name: "Hybrid RRF baseline", provider: "local-hybrid" },
    ],
    synthetic: true,
    ...overrides,
  };
}

export function makeComparabilityReport(overrides: Partial<ComparabilityReport> = {}): ComparabilityReport {
  return {
    status: "comparable",
    rankings_allowed: true,
    cross_provider: true,
    summary: "Providers share the frozen benchmark and comparable result units.",
    checks: [],
    blockers: [],
    warnings: [],
    provider_ids: ["local-bm25"],
    k: 5,
    ...overrides,
  };
}

export function makeQueryRow(
  overrides: {
    queryId?: string;
    text?: string;
    providerId?: string;
    status?: string;
    errorCode?: string;
  } = {},
): QueryMatrixRow {
  const providerId = overrides.providerId ?? "local-bm25";
  const status = overrides.status ?? "completed";
  return {
    query_id: overrides.queryId ?? "q1",
    text: overrides.text ?? "What approvals are required for a purchase above 10,000 USD?",
    language: "en",
    category: "policy",
    difficulty: "easy",
    filters: {},
    has_access_context: false,
    providers: {
      [providerId]: {
        status,
        metrics: status === "completed" ? { "ndcg@5": 0.9, "recall@5": 1 } : {},
        latency_ms: status === "completed" ? 12 : null,
        attempts: 1,
        retrieved_count: status === "completed" ? 5 : 0,
        relevant_count: status === "completed" ? 1 : 0,
        error:
          status === "failed"
            ? {
                code: overrides.errorCode ?? "PROVIDER_AUTH_MISSING",
                message: "No delegated token for adapter validation.",
                error_class: "ProviderAuthError",
                retryable: false,
                http_status: 401,
              }
            : null,
      },
    },
  };
}

export function makeRunDetail(
  options: {
    status?: RunStatus;
    providers?: Array<{ provider_id: string; name: string; execution_mode?: "local" | "fixture" | "live" }>;
    counts?: { pending: number; running: number; completed: number; failed: number; cancelled: number };
    queryResults?: QueryMatrixRow[];
  } = {},
): RunDetail {
  const status = options.status ?? "completed";
  const counts = options.counts ?? { pending: 0, running: 0, completed: 54, failed: 0, cancelled: 0 };
  const total = counts.pending + counts.running + counts.completed + counts.failed + counts.cancelled;
  const providers = options.providers ?? [{ provider_id: "local-bm25", name: "BM25 baseline" }];
  const dataset = makeDatasetSummary();
  const providerSummaries = providers.map((provider) => ({
    provider_id: provider.provider_id,
    name: provider.name,
    provider_key: provider.provider_id,
    execution_mode: provider.execution_mode ?? "local",
    k: 5,
    queries_attempted: 2,
    queries_completed: 0,
    queries_failed: 0,
    error_rate: null,
    metrics: {},
    latency: { n: 0, mean_ms: null, p50_ms: null, p95_ms: null, min_ms: null, max_ms: null },
    throughput: {
      window_seconds: null,
      completed_calls_per_second: null,
      terminal_calls_per_second: null,
      completed_calls_in_window: 0,
      terminal_calls_in_window: 0,
      definition: "Observed completed and terminal calls per second over the provider's timestamped terminal-call window.",
    },
    failure_breakdown: { failed_calls: 0, categories: [] },
    counts: {},
    cost: {
      provider_id: provider.provider_id,
      completed_queries: 0,
      api_calls_observed: 0,
      api_calls_observed_minimum: 0,
      api_calls_unknown_queries: 0,
      copilot_credits_observed: null,
      copilot_credits_unknown_queries: 0,
      estimated_cost_usd: null,
      measured_cost_usd: null,
      not_billed_usd: 0,
      unknown_cost_queries: 0,
      cost_bases: [],
      cost_complete_for_completed_queries: true,
      retry_count: 0,
      throttled_count: 0,
      billing_notes: [],
      pricing_sources: [],
    },
    config_public: {
      id: provider.provider_id,
      provider: provider.provider_id,
      name: provider.name,
      settings: {},
      corpus_binding: null,
      indexing_status: "unknown",
      index_freshness: null,
      execution_mode: provider.execution_mode ?? "local",
      notes: null,
    },
  })) as unknown as ProviderSummary[];
  const queryResults =
    options.queryResults ??
    (counts.completed > 0
      ? [makeQueryRow({ queryId: "q1" }), makeQueryRow({ queryId: "q2" })]
      : [makeQueryRow({ queryId: "q1", status: "failed" }), makeQueryRow({ queryId: "q2", status: "failed" })]);
  return {
    ok: true,
    run: {
      id: "run_1",
      name: "UI benchmark",
      config: {
        name: "UI benchmark",
        dataset_id: dataset.manifest.id,
        dataset_version: dataset.manifest.version,
        dataset_sha256: "abc123",
        k: 5,
        concurrency: 2,
        max_retries: 2,
        backoff_seconds: 0.5,
        timeout_seconds: 30,
        seed: 20260717,
        bootstrap_samples: 100,
        store_raw_responses: true,
        relevance_threshold: 1,
        metrics: ["ndcg", "recall"],
        notes: null,
      },
      status,
      created_at: CREATED,
      started_at: status === "pending" ? null : CREATED,
      finished_at: status === "running" || status === "pending" ? null : CREATED,
      updated_at: CREATED,
      environment: {
        app_version: "0.1.0",
        python_version: "3.11",
        platform: "test",
        machine: "test",
        os_release: "test",
        git_commit: null,
        captured_at: CREATED,
        seed: 20260717,
        timezone: "UTC",
      },
      clock: {
        elapsed_seconds: status === "pending" ? null : 1.2,
        started_at: status === "pending" ? null : CREATED,
        finished_at: status === "running" || status === "pending" ? null : CREATED,
      },
    },
    progress: {
      counts: { ...counts, total },
      status,
      completed_fraction: total ? (counts.completed + counts.failed + counts.cancelled) / total : 0,
      elapsed_seconds: status === "pending" ? null : 1.2,
      eta_seconds: null,
      eta_is_estimate: false,
      run_id: "run_1",
      active_items: [],
    },
    dataset: { manifest: dataset.manifest, stats: dataset.stats },
    comparability: makeComparabilityReport({ provider_ids: providers.map((provider) => provider.provider_id) }),
    totals: {
      queries: 2,
      provider_calls_total: total,
      calls_completed: counts.completed,
      calls_failed: counts.failed,
      calls_cancelled: counts.cancelled,
      calls_pending: counts.pending,
    },
    providers: providerSummaries,
    query_results: queryResults,
    metric_definitions: {},
    limitations: [],
    events: [],
    run_artifacts_note: "",
  };
}

export function makeQueryDetail(
  options: {
    providerStatus?: string;
    providerError?: QueryDetailProvider["error"];
    question?: string;
  } = {},
): QueryDetail {
  const status = options.providerStatus ?? "running";
  return {
    ok: true,
    run_id: "run_1",
    query: {
      id: "q1",
      text: options.question ?? "What approvals are required for a purchase above 10,000 USD?",
      language: "en",
      category: "policy",
      difficulty: "easy",
      expected_answer: null,
      supporting_evidence: [],
      filters: {},
      access_context: null,
      metadata: {},
    },
    judgments: [],
    providers: [
      {
        provider_id: "local-bm25",
        name: "BM25 baseline",
        provider_key: "local-bm25",
        execution_mode: "local",
        status,
        attempts: 1,
        started_at: status === "running" ? CREATED : null,
        finished_at: status === "running" ? null : CREATED,
        latency_ms: status === "running" ? null : 12,
        metrics: {},
        error: options.providerError ?? null,
        response: null,
        hits: [],
      },
    ],
  };
}

function makeCompareSide(providerId: string, providerName: string, runId: string): CompareSide {
  return {
    run_id: runId,
    run_name: "UI benchmark",
    provider_id: providerId,
    provider_name: providerName,
    provider_key: providerId,
    execution_mode: "local",
    k: 5,
    status: "running",
    created_at: CREATED,
    summary: {
      queries_completed: 27,
      queries_attempted: 27,
      queries_failed: 0,
      error_rate: 0,
      metrics: {},
    } as unknown as CompareSide["summary"],
    comparability: makeComparabilityReport(),
  };
}

export function makeCompareResponse(
  options: {
    runId?: string;
    leftMean?: number;
    rightMean?: number;
    difference?: number;
  } = {},
): CompareResponse {
  const runId = options.runId ?? "run_1";
  const leftMean = options.leftMean ?? 0.9;
  const rightMean = options.rightMean ?? 0.88;
  const difference = options.difference ?? rightMean - leftMean;
  return {
    ok: true,
    left: makeCompareSide("local-bm25", "BM25 baseline", runId),
    right: makeCompareSide("local-hybrid", "Hybrid RRF baseline", runId),
    dataset: { id: "synthetic-enterprise", version: "1.0.0", synthetic: true, sha256: "abc123" },
    status: "comparable",
    rankings_allowed: true,
    same_k: true,
    checks: [
      {
        id: "same_top_k",
        title: "Both runs evaluate the same top-K",
        passed: true,
        severity: "pass",
        impact: "blocks_ranking",
        detail: "Left k=5; right k=5.",
        remediation: null,
      },
    ],
    metrics: {
      "ndcg@5": {
        left_mean: leftMean,
        right_mean: rightMean,
        difference,
        ci_low: difference - 0.05,
        ci_high: difference + 0.05,
        probability_improved: 0.3,
        n: 27,
        metric_key: "ndcg@5",
        definition: "Exponential-gain nDCG@K.",
        unit: "0–1",
        direction: "right_minus_left",
        power_guidance: {
          available: true,
          method: "normal-approximation paired mean-difference planning (two-sided)",
          alpha: 0.05,
          target_power: 0.8,
          observed_n: 27,
          observed_mean_difference: difference,
          observed_sd_difference: 0.05,
          observed_effect_dz: difference / 0.05,
          mde_at_observed_n: 0.06,
          required_pairs_for_observed_effect: 17,
          achievable_power_at_observed_n: 0.35,
          assumptions: "Planning aid only; ignores multiplicity, clustering and non-normality.",
        },
      },
      "coverage@5": {
        left_mean: null,
        right_mean: null,
        difference: null,
        ci_low: null,
        ci_high: null,
        probability_improved: null,
        n: 0,
        metric_key: "coverage@5",
        definition: "Micro document coverage.",
        unit: "0–1",
        direction: "right_minus_left",
        left_summary: makeMetric({ key: "coverage@5", name: "coverage", value: 1, mean: 1, ci_low: null, ci_high: null, micro: true }),
        right_summary: makeMetric({ key: "coverage@5", name: "coverage", value: 1, mean: 1, ci_low: null, ci_high: null, micro: true }),
      },
    },
    query_metrics: { left: {}, right: {} },
    query_meta: {},
    samples: 100,
    limitations: [],
    comparison_summary: "Paired comparison uses queries with a defined metric on both sides.",
  };
}
