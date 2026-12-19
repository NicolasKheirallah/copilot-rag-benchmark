import type {
  MetricSummary,
  ProviderDefinition,
  RunStatus,
} from "../api/types";

export const NUMBER_DASH = "—";

export function formatMetric(value: number | null | undefined, digits = 3): string {
  if (value === null || value === undefined || Number.isNaN(value) || !Number.isFinite(value)) {
    return NUMBER_DASH;
  }
  return value.toFixed(digits);
}

export function formatSigned(value: number | null | undefined, digits = 3): string {
  if (value === null || value === undefined || Number.isNaN(value) || !Number.isFinite(value)) {
    return NUMBER_DASH;
  }
  return `${value > 0 ? "+" : value < 0 ? "−" : ""}${Math.abs(value).toFixed(digits)}`;
}

export function formatPercent(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return NUMBER_DASH;
  return `${(value * 100).toFixed(digits)}%`;
}

export function formatMs(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return NUMBER_DASH;
  if (value >= 1000) return `${(value / 1000).toFixed(2)} s`;
  return `${value.toFixed(value >= 100 ? 0 : 1)} ms`;
}

export function formatNumber(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return NUMBER_DASH;
  return new Intl.NumberFormat(undefined, { maximumFractionDigits: 1 }).format(value);
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return NUMBER_DASH;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

export function formatDateShort(value: string | null | undefined): string {
  if (!value) return NUMBER_DASH;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric" }).format(date);
}

export function formatDuration(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || !Number.isFinite(seconds)) return NUMBER_DASH;
  const clamped = Math.max(0, seconds);
  if (clamped < 60) return `${clamped.toFixed(clamped < 10 ? 1 : 0)} s`;
  const minutes = Math.floor(clamped / 60);
  const remainder = Math.round(clamped % 60);
  if (minutes < 60) return `${minutes}m ${remainder}s`;
  const hours = Math.floor(minutes / 60);
  return `${hours}h ${minutes % 60}m`;
}

export function formatCi(metric: MetricSummary | undefined, digits = 3): string {
  if (!metric || metric.value === null) return NUMBER_DASH;
  if (metric.ci_low === null || metric.ci_high === null) return formatMetric(metric.value, digits);
  return `${formatMetric(metric.value, digits)} [${formatMetric(metric.ci_low, digits)}, ${formatMetric(metric.ci_high, digits)}]`;
}

export function metricValue(
  metrics: Record<string, MetricSummary>,
  base: string,
  k: number,
): MetricSummary | undefined {
  return metrics[`${base}@${k}`];
}

export function humanizeKey(key: string): string {
  const [base, suffix] = key.split("@");
  const labels: Record<string, string> = {
    precision: "Precision",
    recall: "Recall",
    hit_rate: "Hit rate",
    mrr: "MRR",
    map: "MAP",
    ndcg: "nDCG",
    coverage: "Coverage (micro)",
    duplicate_rate: "Duplicate rate",
    missing_source_rate: "Missing-source rate",
  };
  const label = labels[base] ?? base;
  return suffix ? `${label}@${suffix}` : label;
}

export function humanizeCategory(category: string): string {
  return category
    .split(/[-_]/)
    .map((part) => (part ? part[0].toUpperCase() + part.slice(1) : part))
    .join(" ");
}

export function humanizeToken(value: string): string {
  return value.replaceAll("_", " ").replaceAll("-", " ");
}

export function isActiveStatus(status: RunStatus): boolean {
  return ["pending", "running", "paused", "cancelling"].includes(status);
}

export function isTerminalStatus(status: RunStatus): boolean {
  return ["completed", "completed_with_errors", "failed", "cancelled"].includes(status);
}

/**
 * Compact fingerprint of a run's observable progress. Use it in TanStack Query
 * keys when derived evidence (query detail, reports, comparisons) must refresh
 * as an active run advances instead of serving an old snapshot.
 */
export function runProgressRevision(run: {
  status: string;
  completed_items: number;
  failed_items: number;
}): string {
  return `${run.status}:${run.completed_items}:${run.failed_items}`;
}

export type StatusTone = "brand" | "success" | "warning" | "danger" | "neutral" | "subtle";

export function runStatusTone(status: RunStatus): StatusTone {
  switch (status) {
    case "completed":
      return "success";
    case "completed_with_errors":
    case "paused":
      return "warning";
    case "failed":
    case "cancelled":
      return "danger";
    case "running":
      return "brand";
    default:
      return "neutral";
  }
}

export function runStatusLabel(status: RunStatus): string {
  const labels: Record<RunStatus, string> = {
    pending: "Queued",
    running: "Running",
    paused: "Paused",
    cancelling: "Cancelling",
    cancelled: "Cancelled",
    completed: "Completed",
    completed_with_errors: "Completed with errors",
    failed: "Failed",
  };
  return labels[status] ?? status;
}

export function providerColor(index: number): string {
  const colors = [
    "var(--colorBrandForeground1)",
    "var(--colorPaletteTealForeground2)",
    "var(--colorPalettePurpleForeground2)",
    "var(--colorPaletteDarkOrangeForeground2)",
    "var(--colorPaletteGreenForeground2)",
    "var(--colorPaletteBerryForeground2)",
  ];
  return colors[index % colors.length];
}

export function executionModeLabel(mode: string): string {
  if (mode === "local") return "Local";
  if (mode === "fixture") return "Fixture";
  return "Live";
}

export function executionModeTone(mode: string): StatusTone {
  if (mode === "local") return "success";
  if (mode === "fixture") return "warning";
  return "brand";
}

export function maturityLabel(maturity: string): string {
  const labels: Record<string, string> = {
    ga: "Generally available",
    preview: "Preview / fixture-ready",
    reference: "Reference implementation",
    fixture: "Fixture mode",
    unverified: "Unverified",
  };
  return labels[maturity] ?? maturity;
}

export function providerCapabilitySummary(provider: ProviderDefinition): string {
  const caps = provider.capabilities;
  const pieces = [
    caps.metadata_filters ? "metadata filters" : "no metadata filters",
    caps.passage_retrieval ? "passage-capable" : "document results",
    caps.permission_trimming === "provider" ? "service-side ACL trimming" : "local ACL trimming",
  ];
  return pieces.join(" · ");
}

export function capitalize(value: string): string {
  return value ? value[0].toUpperCase() + value.slice(1) : value;
}

export function clampText(value: string, max = 140): string {
  return value.length > max ? `${value.slice(0, max - 1)}…` : value;
}

export function newestFirst<T extends { created_at: string }>(items: T[]): T[] {
  return [...items].sort((a, b) => b.created_at.localeCompare(a.created_at));
}

const ERROR_REMEDIATIONS: Record<string, string> = {
  PROVIDER_AUTH_REQUIRED:
    "Check the provider token or sign-in, delegated permissions, tenant consent and token audience before running again.",
  PROVIDER_AUTH_MISSING:
    "Check the provider token or sign-in, delegated permissions, tenant consent and token audience before running again.",
  PROVIDER_RATE_LIMITED:
    "Respect Retry-After, reduce concurrency or request volume, then run the failed work again.",
  PROVIDER_UNAVAILABLE:
    "The upstream returned a temporary server error. Wait briefly, retry, and inspect provider status if it persists.",
  PROVIDER_REQUEST_REJECTED:
    "Inspect the full message and re-run preflight to fix filters, K/result limits or other request constraints.",
  PROVIDER_INPUT_INVALID:
    "Inspect the full message and re-run preflight to fix filters, K/result limits or other request constraints.",
  PROVIDER_HTTP_ERROR:
    "Inspect the HTTP status and provider message; do not retry blindly.",
  NETWORK_ERROR:
    "Check connectivity, TLS/proxy settings and the configured endpoint; no provider response was received.",
  FIXTURE_MISSING:
    "Add this query to the fixture mapping or switch execution mode. Fixture runs are adapter validation only.",
  FIXTURE_INVALID:
    "Correct the fixture payload to the documented provider response shape before running again.",
  MALFORMED_PROVIDER_RESPONSE:
    "Check the provider API schema/version or recorded fixture shape; treat this as an adapter defect until corrected.",
  MCP_DEPENDENCY_MISSING:
    "Install the optional MCP dependency and confirm Work IQ enablement and consent for this tenant.",
  EMBEDDING_DEPENDENCY_MISSING:
    "Install the optional embeddings dependency or use a hashed lexical baseline instead.",
  EMBEDDING_DIMENSION_MISMATCH:
    "Use one embedding model/dimension consistently for the index and query vectors.",
  EMBEDDING_MODEL_UNAVAILABLE:
    "Confirm the configured embedding model is installed and available, or use a hashed lexical baseline.",
  UNSUPPORTED_FILTERS:
    "Choose a provider that supports the required filters or remove them; preflight fairness checks depend on this.",
  UNSUPPORTED_CAPABILITY:
    "Review declared provider capabilities and choose an adapter that supports this request shape.",
  UNSAFE_GRAPH_FILTER_QUERY:
    "Use allowlisted Graph Search filter syntax and re-run preflight; this query was blocked before transport.",
  RESULT_LIMIT_UNSUPPORTED:
    "Use a K value within the provider's advertised limit.",
  QUERY_TOO_LONG:
    "Shorten the query to the provider's documented length limit.",
  PROVIDER_INTERRUPTED:
    "The call was interrupted by run control. Inspect the run status before continuing with pending work.",
  UNEXPECTED_ERROR:
    "Inspect the local engine terminal diagnostics; no safe automatic remedy is inferred from this error class.",
};

export function errorRemediation(code: string): string {
  return (
    ERROR_REMEDIATIONS[code] ??
    "Review the full message and error class; no automatic remedy is inferred for this error code."
  );
}
