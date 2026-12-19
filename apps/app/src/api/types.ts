export type RunStatus =
  | "pending"
  | "running"
  | "paused"
  | "cancelling"
  | "cancelled"
  | "completed"
  | "completed_with_errors"
  | "failed";

export type ExecutionMode = "live" | "fixture" | "local";
export type ComparabilityStatus = "comparable" | "limited" | "not_comparable";
export type ThemePreference = "light" | "dark" | "high-contrast" | "system";
export type Density = "comfortable" | "compact";

export interface ApiErrorEnvelope {
  ok: false;
  error: { code: string; message: string };
}

export interface DatasetManifest {
  schema_version: string;
  id: string;
  version: string;
  name: string;
  description: string;
  synthetic: boolean;
  license: string;
  created_at: string;
  corpus_version: string;
  languages: string[];
  tags: string[];
  source: string | null;
  content_sha256: string | null;
  metadata: Record<string, unknown>;
}

export interface DatasetStats {
  documents: number;
  queries: number;
  judgments: number;
  positive_judgments: number;
  multi_positive_queries: number;
  multi_hop_queries: number;
  synthetic: boolean;
  document_languages: Record<string, number>;
  query_languages: Record<string, number>;
  categories: Record<string, number>;
  difficulties: Record<string, number>;
  grade_distribution: Record<string, number>;
  has_acl: boolean;
  has_filters: number;
  corpus_words: number;
  datasheet_present: boolean;
}

export interface DatasetSummary {
  manifest: DatasetManifest;
  stats: DatasetStats;
}

export interface SyntheticDatasetGenerationRequest {
  seed: number;
  dataset_id: string;
  version: string;
  replace: boolean;
  include_advanced?: boolean;
}

export interface DatasetImportResult {
  ok: boolean;
  dataset: string;
  dataset_id: string;
  version: string;
  name: string;
  synthetic: boolean;
  documents: number;
  queries: number;
  judgments: number;
  content_sha256: string;
  replaced: boolean;
}

export interface SyntheticDatasetGenerationResult {
  ok: boolean;
  dataset: string;
  dataset_id: string;
  version: string;
  name: string;
  synthetic: true;
  seed: number;
  documents: number;
  queries: number;
  judgments: number;
  content_sha256: string;
  replaced: boolean;
  warning: string;
}

export interface ValidationIssue {
  severity: "error" | "warning" | "info";
  code: string;
  message: string;
  record_id: string | null;
}

export interface ValidationReport {
  valid: boolean;
  issue_counts: Record<string, number>;
  issues: ValidationIssue[];
}

export interface RelevantDocument {
  document_id: string;
  grade: number;
  title: string;
  rationale?: string | null;
}

export interface QueryRecord {
  id: string;
  text: string;
  language: string;
  category: string;
  difficulty: "easy" | "medium" | "hard" | "unspecified";
  expected_answer: string | null;
  supporting_evidence: { document_id: string | null; passage: string }[];
  filters: Record<string, unknown>;
  access_context: { principal: string; groups: string[] } | null;
  metadata: Record<string, unknown>;
  relevant_documents?: RelevantDocument[];
}

export interface DocumentRecord {
  id: string;
  title: string;
  text: string;
  language: string;
  uri: string | null;
  metadata: Record<string, unknown>;
  identifiers: Record<string, string>;
  allowed_principals: string[] | null;
}

export interface DatasetHistory {
  ok: boolean;
  dataset_id: string;
  version: string;
  current_sha256: string | null;
  revisions: DatasetManifest[];
}


export interface DatasetDetail {
  ok: boolean;
  manifest: DatasetManifest;
  stats: DatasetStats;
  validation: ValidationReport;
  queries: QueryRecord[];
  documents: DocumentRecord[];
  judgments: { query_id: string; document_id: string; grade: number; rationale: string | null }[];
}

export interface ProviderCapabilities {
  provider_id: string;
  display_name: string;
  family: "custom-rag" | "microsoft-365" | "fixture";
  description: string;
  document_retrieval: boolean;
  passage_retrieval: boolean;
  metadata_filters: boolean;
  filter_description: string;
  pagination: boolean;
  relevance_scores: boolean;
  score_semantics: string;
  citations: boolean;
  permission_trimming: "provider" | "local" | "none" | "unverified";
  cost_metadata: boolean;
  freshness_metadata: boolean;
  streaming: boolean;
  max_top_k: number | null;
  result_unit: "document" | "passage";
  ranking_policy: "provider_order" | "score_desc_derived" | "unranked";
  auth_requirements: string;
  licensing: string;
  maturity: "ga" | "preview" | "reference" | "fixture" | "unverified";
  live_verified: boolean;
  notes: string[];
}

export interface ProviderDefinition {
  key: string;
  name: string;
  family: "custom-rag" | "microsoft-365";
  short_description: string;
  default_settings: Record<string, unknown>;
  execution_modes: ExecutionMode[];
  requires: string;
  cost_summary: string;
  limits: string[];
  docs_url: string;
  live_verified: boolean;
  runnable_now: boolean;
  credential_env: string | null;
  credential_present: boolean | null;
  capabilities: ProviderCapabilities;
}

export interface MetricSummary {
  key: string;
  name: string;
  value: number | null;
  mean?: number | null;
  ci_low: number | null;
  ci_high: number | null;
  n: number;
  missing?: number;
  unit: string;
  definition: string;
  higher_is_better: boolean;
  micro?: boolean;
  failure_penalized_mean?: number | null;
  failure_penalized_n?: number;
  failure_penalized_failed_queries?: number;
  failure_penalized_ineligible_failed_queries?: number;
  failure_penalty_value?: number | null;
}

export interface LatencySummary {
  n: number;
  mean_ms: number | null;
  p50_ms: number | null;
  p95_ms: number | null;
  min_ms: number | null;
  max_ms: number | null;
}

export interface ThroughputSummary {
  window_seconds: number | null;
  completed_calls_per_second: number | null;
  terminal_calls_per_second: number | null;
  completed_calls_in_window: number;
  terminal_calls_in_window: number;
  definition: string;
}

export interface FailureCategory {
  code: string;
  error_class: string;
  retryable: boolean;
  count: number;
}

export interface FailureBreakdown {
  failed_calls: number;
  categories: FailureCategory[];
}

export interface CostSummary {
  provider_id: string;
  completed_queries: number;
  api_calls_observed: number | null;
  api_calls_observed_minimum: number;
  api_calls_unknown_queries: number;
  copilot_credits_observed: number | null;
  copilot_credits_unknown_queries: number;
  estimated_cost_usd: number | null;
  measured_cost_usd: number | null;
  not_billed_usd: number | null;
  unknown_cost_queries: number;
  cost_bases: string[];
  cost_complete_for_completed_queries: boolean;
  retry_count: number;
  throttled_count: number;
  billing_notes: string[];
  pricing_sources: string[];
}

export interface PublicProviderConfig {
  id: string;
  provider: string;
  name: string;
  settings: Record<string, unknown>;
  corpus_binding: string | null;
  indexing_status: "complete" | "partial" | "unknown";
  index_freshness: string | null;
  index_snapshot_id?: string | null;
  index_snapshot_sha256?: string | null;
  execution_mode: ExecutionMode;
  notes: string | null;
}

export interface ProviderSummary {
  provider_id: string;
  k: number;
  queries_attempted: number;
  queries_completed: number;
  queries_failed: number;
  error_rate: number | null;
  metrics: Record<string, MetricSummary>;
  latency: LatencySummary;
  throughput?: ThroughputSummary;
  failure_breakdown?: FailureBreakdown;
  counts: Record<string, number>;
  name: string;
  provider_key: string;
  execution_mode: ExecutionMode;
  cost: CostSummary;
  config_public: PublicProviderConfig;
}

export interface RunProviderRef {
  id: string;
  name: string;
  provider: string;
}

export interface RunListItem {
  id: string;
  name: string;
  status: RunStatus;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  updated_at: string;
  total_items: number;
  completed_items: number;
  failed_items: number;
  progress: number;
  mean_latency_ms: number | null;
  dataset_id: string;
  dataset_version: string;
  dataset_sha256: string;
  selected_query_count?: number;
  relevance_threshold?: number;
  dataset_query_count?: number | null;
  k: number;
  providers: RunProviderRef[];
  synthetic: boolean | null;
}

export interface ComparabilityCheck {
  id: string;
  title: string;
  passed: boolean;
  severity: "pass" | "warning" | "blocker" | "error" | string;
  impact: string;
  detail: string;
  remediation: string | null;
}

export interface ComparabilityReport {
  status: ComparabilityStatus;
  rankings_allowed: boolean;
  cross_provider: boolean;
  summary: string;
  checks: ComparabilityCheck[];
  blockers: ComparabilityCheck[];
  warnings: ComparabilityCheck[];
  provider_ids: string[];
  k: number;
  limit_interpretation?: string;
  ranking_metrics_available?: boolean;
  ranking_policies?: Record<string, "provider_order" | "score_desc_derived" | "unranked">;
}

export interface PreflightResponse {
  ok: boolean;
  preflight: {
    comparability: ComparabilityReport;
    filter_errors: Record<string, string[]>;
    expected_calls: number;
    query_count: number;
    provider_count: number;
    can_run: boolean;
    blocking_reasons: string[];
    providers: {
      id: string;
      provider: string;
      name: string;
      execution_mode: ExecutionMode;
      capabilities: ProviderCapabilities;
    }[];
  };
  dataset: { id: string; version: string; name: string; synthetic: boolean; sha256: string };
  advisories: string[];
}

export interface ProviderCell {
  status: "pending" | "running" | "completed" | "failed" | "cancelled" | string;
  metrics: Record<string, number | null>;
  latency_ms: number | null;
  attempts: number;
  retrieved_count: number;
  relevant_count: number;
  error: { code: string; message: string; error_class: string; retryable: boolean; http_status: number | null } | null;
}

export interface QueryMatrixRow {
  query_id: string;
  text: string;
  language: string;
  category: string;
  difficulty: string;
  filters: Record<string, unknown>;
  has_access_context: boolean;
  providers: Record<string, ProviderCell>;
}

export interface CoverageProgress {
  counts: {
    pending: number;
    running: number;
    completed: number;
    failed: number;
    cancelled: number;
    total: number;
  };
  status: RunStatus;
  completed_fraction: number;
  elapsed_seconds: number | null;
  eta_seconds: number | null;
  eta_is_estimate: boolean;
  run_id: string;
  active_items?: { query_id: string; provider_id: string }[];
}

export interface RunDetail {
  ok: boolean;
  run: {
    id: string;
    name: string;
    config: {
      name: string;
      dataset_id: string;
      dataset_version: string;
      dataset_sha256: string;
      k: number;
      concurrency: number;
      max_retries: number;
      backoff_seconds: number;
      timeout_seconds: number;
      seed: number;
      bootstrap_samples: number;
      store_raw_responses: boolean;
      relevance_threshold: number;
      metrics: string[];
      notes: string | null;
      query_ids?: string[] | null;
    };
    status: RunStatus;
    created_at: string;
    started_at: string | null;
    finished_at: string | null;
    updated_at: string;
    environment: {
      app_version: string;
      python_version: string;
      platform: string;
      machine: string;
      os_release: string;
      git_commit: string | null;
      captured_at: string;
      seed: number;
      timezone: string | null;
    };
    clock: { elapsed_seconds: number | null; started_at: string | null; finished_at: string | null };
  };
  progress: CoverageProgress;
  dataset: { manifest: DatasetManifest; stats: DatasetStats };
  comparability: ComparabilityReport;
  totals: {
    queries: number;
    provider_calls_total: number;
    calls_completed: number;
    calls_failed: number;
    calls_cancelled: number;
    calls_pending: number;
  };
  providers: ProviderSummary[];
  query_results: QueryMatrixRow[];
  metric_definitions: Record<string, string>;
  limitations: string[];
  events: { seq: number; at: string; kind: string; payload: Record<string, unknown> | null }[];
  run_artifacts_note: string;
}

export interface QueryJob {
  job_id: string;
  run_id: string;
  status: "queued" | "running" | "settled" | "failed" | string;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  error: string | null;
  progress?: CoverageProgress | null;
}

export interface HitRecord {
  rank: number;
  document_id: string | null;
  passage_id: string | null;
  title: string;
  text: string;
  source_url: string | null;
  score: number | null;
  score_kind: string;
  metadata: Record<string, any>;
  native_ids: Record<string, string>;
  document_exists_in_corpus?: boolean;
  document_metadata?: Record<string, unknown> | null;
  judged_grade?: number | null;
}

export interface QueryDetailProvider {
  provider_id: string;
  name: string;
  provider_key: string;
  execution_mode: ExecutionMode;
  status: string;
  attempts: number;
  started_at: string | null;
  finished_at: string | null;
  latency_ms: number | null;
  metrics: Record<string, number | null>;
  error: { code: string; message: string; error_class: string; retryable: boolean; http_status: number | null } | null;
  response: {
    hits: HitRecord[];
    ranking_policy: string;
    score_semantics: string;
    source_unit: string;
    diagnostics: Record<string, any>;
    usage: Record<string, any>;
    cost: { amount: number | null; currency: string; basis: string; note: string; pricing_source: string | null };
    latency_ms: number | null;
    retry_count: number;
    throttled_count: number;
    raw_response: Record<string, unknown> | null;
    [key: string]: unknown;
  } | null;
  hits: HitRecord[];
}

export interface QueryDetail {
  ok: boolean;
  run_id: string;
  query: QueryRecord;
  judgments: { document_id: string; grade: number; rationale: string | null; title: string }[];
  providers: QueryDetailProvider[];
}

export interface TrendQualityPoint {
  run_id: string;
  run_name: string;
  created_at: string;
  provider_id: string;
  provider_name: string;
  provider_key: string;
  execution_mode: ExecutionMode;
  k: number;
  synthetic: boolean | null;
  dataset_id?: string;
  dataset_version?: string;
  dataset_sha256?: string;
  queries_completed: number;
  queries_attempted: number;
  queries_failed?: number;
  ndcg: number | null;
  recall: number | null;
  mrr: number | null;
  precision: number | null;
}

export interface TrendPerformancePoint {
  run_id: string;
  run_name: string;
  created_at: string;
  provider_id: string;
  provider_key?: string;
  provider_name: string;
  execution_mode: ExecutionMode;
  k: number;
  synthetic: boolean | null;
  dataset_id?: string;
  dataset_version?: string;
  dataset_sha256?: string;
  queries_completed?: number;
  queries_attempted?: number;
  queries_failed?: number;
  p95_ms: number | null;
  p50_ms: number | null;
  mean_ms: number | null;
  completed_calls_per_second?: number | null;
  terminal_calls_per_second?: number | null;
  window_seconds?: number | null;
  error_rate: number | null;
  retry_count: number;
  throttled_count: number;
}

export interface RegressionAlert {
  id: string;
  severity: "warning" | string;
  title: string;
  detail: string;
  run_id: string;
  baseline_run_id: string;
  provider_id: string;
  metric: string;
  difference: number;
  ci_low: number | null;
  ci_high: number | null;
  n: number;
  synthetic: boolean | null;
}

export interface Overview {
  ok: boolean;
  generated_at: string;
  app: { name: string; version: string; phase: string; workspace: string };
  datasets: {
    count: number;
    documents: number;
    queries: number;
    judgments: number;
    query_languages: Record<string, number>;
  };
  providers: { built_in: number; local_ready: number; live_verified: number; credentials_detected: number };
  runs: { total: number; completed: number; active: number; failed: number };
  recent_runs: RunListItem[];
  active_runs?: RunListItem[];
  latest_run: RunListItem | null;
  latest_providers: Omit<ProviderSummary, "config_public">[];
  quality_trend: TrendQualityPoint[];
  performance_trend: TrendPerformancePoint[];
  regression_alerts: RegressionAlert[];
  defaults: { k: number; concurrency: number; max_retries: number; bootstrap_samples: number };
  privacy: { store_raw_responses: boolean; allow_external_content_upload: boolean; allow_network_in_doctor: boolean };
  workspace_config_name: string;
  supported_report_formats: string[];
}

export interface PowerGuidance {
  available: boolean;
  reason?: string;
  method?: string;
  alpha?: number;
  target_power?: number;
  observed_n?: number;
  observed_mean_difference?: number;
  observed_sd_difference?: number;
  observed_effect_dz?: number | null;
  mde_at_observed_n?: number | null;
  required_pairs_for_observed_effect?: number | null;
  achievable_power_at_observed_n?: number | null;
  assumptions?: string;
}

export interface PowerSimulationEffectRow {
  effect: number;
  power_estimate: number;
  monte_carlo_standard_error: number;
  power_ci_low: number;
  power_ci_high: number;
  analytic_power: number;
  within_tolerance: boolean;
}

export interface PowerSimulation {
  available: boolean;
  reason?: string;
  method?: string;
  alpha?: number;
  simulations?: number;
  seed?: number;
  tolerance?: number;
  observed_n?: number;
  n_pairs?: number;
  observed_mean_difference?: number;
  observed_sd_difference?: number;
  assumptions?: string;
  effect_rows?: PowerSimulationEffectRow[];
}

export interface TostEquivalence {
  available: boolean;
  reason?: string;
  margin?: number;
  alpha?: number;
  n?: number;
  mean_difference?: number;
  sd_difference?: number;
  ci_low?: number;
  ci_high?: number;
  ci_level?: number;
  p_value_lower?: number;
  p_value_upper?: number;
  p_value?: number;
  equivalent?: boolean;
  assumptions?: string;
}

export interface ClusterBootstrapSummary {
  available: boolean;
  n?: number;
  clusters?: number;
  left_mean?: number | null;
  right_mean?: number | null;
  difference?: number | null;
  ci_low?: number | null;
  ci_high?: number | null;
  probability_improved?: number | null;
  max_cluster_size?: number;
  singleton_clusters?: number;
  ci_method?: string;
  assumptions?: string;
  small_sample_warning?: string | null;
}

export interface PairedMetricResult {
  left_mean: number | null;
  right_mean: number | null;
  difference: number | null;
  ci_low: number | null;
  ci_high: number | null;
  probability_improved: number | null;
  n: number;
  metric_key: string;
  definition: string;
  unit: string;
  direction: string;
  left_summary?: MetricSummary;
  right_summary?: MetricSummary;
  failure_penalized?: boolean;
  failed_calls_penalized_left?: number;
  failed_calls_penalized_right?: number;
  p_value?: number | null;
  p_value_method?: string | null;
  p_value_holm?: number | null;
  effect_size_cohens_dz?: number | null;
  power_guidance?: PowerGuidance;
  power_simulation?: PowerSimulation;
  equivalence?: TostEquivalence;
  cluster_bootstrap?: ClusterBootstrapSummary;
  small_sample_warning?: string | null;
  probability_improved_definition?: string;
  multiple_comparison_correction?: string;
}

export interface CompareSide {
  run_id: string;
  run_name: string;
  provider_id: string;
  provider_name: string;
  provider_key: string;
  execution_mode: ExecutionMode;
  k: number;
  status: RunStatus;
  created_at: string;
  summary: Omit<ProviderSummary, "config_public" | "name" | "provider_key" | "execution_mode" | "cost">;
  comparability: ComparabilityReport;
}

export type RegressionGateDecisionName =
  | "regression_detected"
  | "no_regression_detected"
  | "inconclusive"
  | "insufficient_evidence"
  | "not_evaluated";

export interface RegressionGateDecision {
  metric: string;
  max_drop: number;
  decision: RegressionGateDecisionName;
  regressed: boolean;
  comparison_status: string | null;
  rankings_allowed: boolean;
  direction?: "higher_is_better" | "lower_is_better";
  difference?: number | null;
  ci_low?: number | null;
  ci_high?: number | null;
  n?: number;
  reason?: string;
  rule?: string;
  caveat?: string;
  worse_side_ci_bound?: number | null;
  non_inferiority_tolerance?: number;
  non_inferior?: boolean;
}

export interface CompareResponse {
  ok: boolean;
  left: CompareSide;
  right: CompareSide;
  dataset: { id: string; version: string; synthetic: boolean; sha256: string };
  status: "comparable" | "limited" | "not_comparable";
  rankings_allowed: boolean;
  same_k: boolean;
  checks: ComparabilityCheck[];
  metrics: Record<string, PairedMetricResult>;
  query_metrics: Record<"left" | "right", Record<string, Record<string, { status: string; metrics: Record<string, number | null>; relevant_count: number; retrieved_count: number; error: any | null }>>>;
  query_meta: Record<string, { text: string; category: string; language: string; difficulty: string }>;
  samples: number;
  cluster_by?: "category";
  limitations: string[];
  comparison_summary: string;
  regression_gate?: RegressionGateDecision;
}

export interface BenchmarkPayload {
  dataset_id: string;
  dataset_version: string;
  name: string;
  k: number;
  concurrency: number;
  bootstrap_samples: number;
  store_raw_responses?: boolean;
  providers: Array<{
    id?: string;
    provider: string;
    name?: string;
    execution_mode?: ExecutionMode;
    settings?: Record<string, unknown>;
    corpus_binding?: string | null;
    indexing_status?: "complete" | "partial" | "unknown";
    index_freshness?: string | null;
  }>;
}

export interface DashboardDatasetDetail extends DatasetDetail {}

// Deterministic answer-artifact evaluation contracts (experimental).
export interface AnswerMetricDefinition {
  label: string;
  definition: string;
  higher_is_better: boolean;
  range: string;
}

export interface AnswerMetricSummary extends AnswerMetricDefinition {
  mean: number | null;
  ci_low: number | null;
  ci_high: number | null;
  n: number;
  missing: number;
}

export interface AnswerEvaluationCoverage {
  expected_queries: number;
  evaluated_queries: number;
  missing_answer_ids: string[];
  missing_retrieval_ids: string[];
  partial: boolean;
}

export interface AnswerEvaluationSummary {
  answers_evaluated: number;
  status_counts: { answered: number; abstained: number };
  metrics: Record<string, AnswerMetricSummary>;
}

export interface AnswerCitationResolution {
  hit_rank: number;
  in_context: boolean;
  document_id: string | null;
  judged_grade: number | null;
  judged_relevant: boolean;
  quote_supplied: boolean;
  quote_matched: boolean | null;
}

export interface AnswerClaimResolution {
  claim_id: string;
  citations: AnswerCitationResolution[];
  has_valid_citation: boolean;
  has_relevant_citation: boolean;
}

export interface AnswerEvaluationDiagnostics {
  retrieved_hits_considered: number;
  claims_total: number;
  claims_with_any_citation: number;
  claims_with_valid_citation: number;
  claims_with_relevant_citation: number;
  citation_occurrences: number;
  citations_in_context: number;
  citations_out_of_range: number;
  citations_unmapped: number;
  citations_unjudged: number;
  citations_below_threshold: number;
  citations_relevant: number;
  citations_with_quote: number;
  citation_quotes_matched: number;
  answer_token_count: number;
  reference_token_count: number;
}

export interface AnswerEvaluationQueryResult {
  query_id: string;
  status: "answered" | "abstained";
  answer_sha256: string;
  metrics: Record<string, number | null>;
  diagnostics: AnswerEvaluationDiagnostics;
  claims: AnswerClaimResolution[];
  cited_ranks: number[];
}

export interface AnswerEvaluatorIdentity {
  id: string;
  name: string;
  version: string;
  kind: string;
}

export interface AnswerEvaluator extends AnswerEvaluatorIdentity {
  metric_definitions: Record<string, AnswerMetricDefinition>;
}

export interface AnswerEvaluationRunSnapshot {
  id: string;
  name: string;
  status: RunStatus;
  dataset_id: string;
  dataset_version: string;
  dataset_sha256: string;
  k: number;
  relevance_threshold: number;
  seed: number;
  bootstrap_samples: number;
}

export interface AnswerEvaluationProvider {
  id: string;
  provider: string;
  name: string;
}

export interface AnswerArtifactMetadata {
  schema_version: string;
  producer: Record<string, unknown>;
  answers_supplied: number;
  answers_sha256: string;
}

export interface AnswerEvaluationResult {
  schema_version: string;
  kind: "grounded_answer_evaluation";
  evaluation_id: string;
  evaluated_at: string;
  evaluator: AnswerEvaluator;
  run: AnswerEvaluationRunSnapshot;
  provider: AnswerEvaluationProvider;
  answer_artifact: AnswerArtifactMetadata;
  coverage: AnswerEvaluationCoverage;
  results: AnswerEvaluationQueryResult[];
  summary: AnswerEvaluationSummary;
  limitations: string[];
}

export interface AnswerEvaluationRecordMeta {
  id: string;
  run_id: string;
  provider_id: string;
  evaluator_id: string;
  evaluator_version: string;
  answers_sha256: string;
  created_at: string;
}

export interface AnswerEvaluationDetail extends AnswerEvaluationRecordMeta {
  result: AnswerEvaluationResult;
}

export interface AnswerEvaluationListItem extends AnswerEvaluationRecordMeta {
  evaluation_id: string;
  evaluated_at: string;
  summary: AnswerEvaluationSummary;
  coverage: AnswerEvaluationCoverage;
  provider: AnswerEvaluationProvider;
  answer_artifact: AnswerArtifactMetadata;
  evaluator: AnswerEvaluatorIdentity;
}

export interface AnswerEvaluationRequest {
  provider_id: string;
  answers: Record<string, unknown>;
  allow_partial: boolean;
}

// Experimental, opt-in, uncalibrated LLM-judge estimate records.
export interface JudgeMetricSummary {
  label: string;
  definition: string;
  higher_is_better: boolean;
  range: string;
  mean: number | null;
  ci_low: number | null;
  ci_high: number | null;
  n: number;
  missing: number;
}

export interface JudgeEvaluationSummary {
  answers_evaluated: number;
  answers_with_valid_judgments: number;
  answers_with_no_valid_judgments: number;
  repeats_planned: number;
  repeats_valid: number;
  repeats_failed: number;
  status_counts: { answered: number; abstained: number };
  metrics: Record<string, JudgeMetricSummary>;
  agreement: {
    n_answers: number;
    claim_verdict_agreement_mean: number | null;
    answer_relevance_ordinal_agreement_mean: number | null;
    claim_verdict_fleiss_kappa_mean?: number | null;
    claim_verdict_fleiss_kappa_n?: number;
    note: string;
  };
}

export interface JudgeEvaluationRecordMeta {
  id: string;
  run_id: string;
  provider_id: string;
  evaluator_id: string;
  evaluator_version: string;
  prompt_version: string;
  judge_model: string;
  answers_sha256: string;
  created_at: string;
}

export interface JudgeEvaluationListItem extends JudgeEvaluationRecordMeta {
  evaluation_id: string;
  evaluated_at: string;
  summary: JudgeEvaluationSummary;
  coverage: AnswerEvaluationCoverage;
  provider: AnswerEvaluationProvider;
  answer_artifact: AnswerArtifactMetadata;
  evaluator: {
    id: string;
    name: string;
    version: string;
    kind: string;
    prompt_version: string;
  };
}

export interface JudgeAnswerResult {
  query_id: string;
  status: "answered" | "abstained";
  answer_sha256: string;
  claims_supplied: number;
  metrics: { faithfulness: number | null; answer_relevance: number | null };
  repeats_valid: number;
  repeats_failed: number;
  agreement: {
    repeats_compared: number;
    claim_verdict_agreement: number | null;
    claim_verdict_fleiss_kappa?: number | null;
    answer_relevance_ordinal_agreement: number | null;
  };
}

export interface JudgeEvaluationResult {
  schema_version: string;
  kind: "llm_judge_evaluation";
  evaluation_id: string;
  evaluated_at: string;
  evaluator: {
    id: string;
    name: string;
    version: string;
    kind: string;
    prompt_version: string;
    calibration: {
      status: string;
      human_calibration_performed: boolean;
      single_judge: boolean;
      note: string;
    };
  };
  judge: {
    model: string;
    repeats: number;
    temperature?: number;
    endpoint?: string;
    [key: string]: unknown;
  };
  consent: { content_upload_confirmed?: boolean; [key: string]: unknown };
  run: Record<string, unknown>;
  provider: AnswerEvaluationProvider;
  answer_artifact: AnswerArtifactMetadata;
  coverage: AnswerEvaluationCoverage;
  started_at: string;
  finished_at: string;
  results: JudgeAnswerResult[];
  summary: JudgeEvaluationSummary;
  limitations: string[];
}

export interface JudgeEvaluationDetail extends JudgeEvaluationRecordMeta {
  result: JudgeEvaluationResult;
}

export interface JudgeEvaluationCreationRequest {
  provider_id: string;
  answers: Record<string, unknown>;
  endpoint: string;
  model: string;
  allow_content_upload: boolean;
  repeats?: number;
  request_id?: string;
}

export interface JudgeEvaluationCreationResponse {
  ok: boolean;
  evaluation: JudgeEvaluationDetail & JudgeEvaluationListItem;
}

export interface ExtractiveAnswerGenerationRequest {
  provider_id: string;
  max_claims: number;
  max_quote_chars: number;
  allow_partial: boolean;
}

export interface ExtractiveAnswerGenerationResult {
  ok: boolean;
  schema_version: string;
  kind: "extractive_answer_generation";
  generator: {
    id: string;
    name: string;
    version: string;
    kind: string;
    parameters: { max_claims: number; max_quote_chars: number };
  };
  run: Record<string, unknown>;
  provider: AnswerEvaluationProvider;
  document: Record<string, unknown>;
  coverage: {
    expected_queries: number;
    generated_answers: number;
    missing_retrieval_ids: string[];
    partial: boolean;
  };
  summary: {
    answers_generated: number;
    answered: number;
    abstained: number;
    claims_generated: number;
    queries_without_lexical_match: string[];
  };
  details: Array<{
    query_id: string;
    query_terms: string[];
    candidate_sentence_count: number;
    status: "answered" | "abstained";
    selected_claims: Array<{
      claim_id: string;
      hit_rank: number;
      matched_query_terms: string[];
      quote_token_count: number;
      sentence_token_count: number;
    }>;
  }>;
  limitations: string[];
}

export interface WorkspaceStatus {
  ok: boolean;
  initialized: boolean;
  workspace: string;
  version: string;
}

export interface WorkspaceInitializeResult {
  ok: boolean;
  workspace: string;
  initialized: boolean;
  already_initialized: boolean;
  was_existing?: boolean;
  demo_dataset?: string;
  demo_created?: boolean;
  demo_seed?: number;
  demo_synthetic?: boolean;
}

export interface DemoDatasetResult {
  ok: boolean;
  demo_dataset: string;
  demo_created: boolean;
  demo_synthetic: boolean;
  demo_seed: number;
}

export interface LLMAnswerGenerationRequest {
  provider_id: string;
  endpoint: string;
  model: string;
  allow_content_upload: boolean;
  temperature?: number;
  max_tokens?: number;
  request_id?: string;
}

export interface LLMAnswerGenerationResult {
  ok: boolean;
  api_key_used: boolean;
  schema_version: string;
  kind: "llm_answer_generation";
  generator: { id: string; version: string; prompt_version: string; prompt_sha256: string };
  generator_config: Record<string, unknown>;
  run: { id: string; name: string };
  provider: { id: string; provider: string; name: string };
  consent: { content_upload_confirmed: boolean; note: string };
  coverage: {
    expected_queries: number;
    generated_answers: number;
    missing_retrieval_ids: string[];
    partial: boolean;
  };
  document: Record<string, unknown>;
  details: Array<{
    query_id: string;
    status: "answered" | "abstained";
    request_sha256: string;
    response_id: string | null;
    usage: Record<string, unknown> | null;
    raw_content: string;
    evidence: Array<Record<string, unknown>>;
    claims_generated: number;
    answered: boolean;
  }>;
  limitations: string[];
}


export interface ThresholdSensitivityMetric {
  mean: number | null;
  ci_low: number | null;
  ci_high: number | null;
  n: number | null;
  missing: number | null;
}

export interface ThresholdSensitivityProvider {
  provider_id: string;
  queries_completed: number;
  metrics: Record<string, ThresholdSensitivityMetric>;
}

export interface ThresholdSensitivityThreshold {
  threshold: number;
  is_primary_threshold: boolean;
  providers: ThresholdSensitivityProvider[];
}

export interface ThresholdSensitivityResponse {
  ok: boolean;
  run_id: string;
  primary_relevance_threshold: number;
  k: number;
  method: string;
  caveat: string;
  thresholds: ThresholdSensitivityThreshold[];
}

export interface JudgeOverrideRecord {
  id: string;
  judge_evaluation_id: string;
  run_id: string;
  query_id: string;
  reviewer: string;
  decision: "confirm" | "override";
  faithfulness: number | null;
  answer_relevance: number | null;
  rationale: string;
  created_at: string;
}

export interface JudgeOverrideReport {
  ok: boolean;
  schema: string;
  judge_evaluation_id: string;
  run_id: string;
  queries: {
    query_id: string;
    original_metrics: { faithfulness: number | null; answer_relevance: number | null };
    effective_metrics: { faithfulness: number | null; answer_relevance: number | null };
    human_decision: "confirm" | "override" | null;
    human_reviewer: string | null;
    override_id: string | null;
    overridden_fields: string[];
  }[];
  history: JudgeOverrideRecord[];
  counts: { history_records: number; queries_confirmed: number; queries_overridden: number };
  limitations: string[];
}

export interface JudgeOverrideCreateRequest {
  query_id: string;
  reviewer: string;
  decision: "confirm" | "override";
  rationale: string;
  faithfulness?: number;
  answer_relevance?: number;
}
