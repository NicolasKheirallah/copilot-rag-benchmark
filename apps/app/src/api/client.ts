import type {
  AnswerEvaluationDetail,
  AnswerEvaluationListItem,
  AnswerEvaluationRequest,
  ApiErrorEnvelope,
  BenchmarkPayload,
  CompareResponse,
  DatasetDetail,
  DatasetHistory,
  DatasetImportResult,
  DatasetSummary,
  DemoDatasetResult,
  ExtractiveAnswerGenerationRequest,
  ExtractiveAnswerGenerationResult,
  JudgeEvaluationCreationRequest,
  JudgeEvaluationCreationResponse,
  JudgeEvaluationDetail,
  JudgeEvaluationListItem,
  JudgeOverrideCreateRequest,
  JudgeOverrideRecord,
  JudgeOverrideReport,
  LLMAnswerGenerationRequest,
  LLMAnswerGenerationResult,
  Overview,
  PreflightResponse,
  ProviderDefinition,
  QueryDetail,
  QueryJob,
  RunDetail,
  RunListItem,
  SyntheticDatasetGenerationRequest,
  SyntheticDatasetGenerationResult,
  ThresholdSensitivityResponse,
  WorkspaceInitializeResult,
  WorkspaceStatus,
} from "./types";

const TOKEN_STORAGE_KEY = "crab.session.token";
let sessionToken: string | null = null;
let authFailureHandler: ((message: string) => void) | null = null;

/**
 * Register a single listener that is notified whenever the local engine rejects
 * the current session token. The client clears its stored token before calling
 * the handler so a stale token cannot keep re-triggering unauthorized requests.
 */
export function setAuthFailureHandler(handler: ((message: string) => void) | null): void {
  authFailureHandler = handler;
}

function readStoredToken(): string | null {
  try {
    return sessionStorage.getItem(TOKEN_STORAGE_KEY)?.trim() || null;
  } catch {
    return null;
  }
}

function clearStoredSession(): void {
  sessionToken = null;
  try {
    sessionStorage.removeItem(TOKEN_STORAGE_KEY);
  } catch {
    // Session storage can be unavailable in hardened browser contexts.
  }
}

export function clearSessionToken(): void {
  clearStoredSession();
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

/**
 * Capture the per-process local session token from the launch URL and remove it
 * from the address bar/history so it does not leak in shared screenshots or
 * links. Returns whether a token is attached.
 */
export function initSessionToken(): boolean {
  const url = new URL(window.location.href);
  const rawFromUrl = url.searchParams.get("token");
  const fromUrl = rawFromUrl?.trim() || null;
  if (rawFromUrl !== null) {
    if (fromUrl) {
      try {
        sessionStorage.setItem(TOKEN_STORAGE_KEY, fromUrl);
      } catch {
        // Session storage can be unavailable in hardened browser contexts; the
        // in-memory token still works for this tab.
      }
    }
    // Always remove even an empty token parameter so it never lingers in the
    // address bar. An empty `?token=` falls back to an existing stored token.
    url.searchParams.delete("token");
    window.history.replaceState(window.history.state, "", `${url.pathname}${url.search}${url.hash}`);
  }
  sessionToken = fromUrl ?? readStoredToken();
  return Boolean(sessionToken);
}

export function setSessionToken(token: string): void {
  const normalized = token.trim();
  sessionToken = normalized || null;
  try {
    if (normalized) sessionStorage.setItem(TOKEN_STORAGE_KEY, normalized);
    else sessionStorage.removeItem(TOKEN_STORAGE_KEY);
  } catch {
    // in-memory session remains valid
  }
}

export function hasSessionToken(): boolean {
  return Boolean(sessionToken);
}

function authHeaders(): Record<string, string> {
  if (!sessionToken) {
    throw new ApiError(401, "UNAUTHORIZED", "No local session token is attached to this tab.");
  }
  return { Authorization: `Bearer ${sessionToken}` };
}

async function parseError(response: Response): Promise<ApiError> {
  let envelope: Partial<ApiErrorEnvelope> | null = null;
  try {
    envelope = (await response.json()) as Partial<ApiErrorEnvelope>;
  } catch {
    // non-JSON error
  }
  const code = envelope?.error?.code ?? `HTTP_${response.status}`;
  let message = envelope?.error?.message ?? `The local engine returned HTTP ${response.status}.`;
  if (response.status === 401) {
    message =
      "This local session is not authorized. Restart the local engine and reopen the authenticated launch URL it prints.";
    clearStoredSession();
    authFailureHandler?.(message);
  }
  return new ApiError(response.status, code, message);
}

export async function apiGet<T>(path: string, signal?: AbortSignal): Promise<T> {
  // Resolve auth headers before the network try/catch so a missing token is
  // reported as UNAUTHORIZED rather than being rewritten as ENGINE_UNREACHABLE.
  const headers = { Accept: "application/json", ...authHeaders() };
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method: "GET",
      headers,
      signal,
      cache: "no-store",
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError(0, "ENGINE_UNREACHABLE", "The local engine is not reachable. Start it with `copilot-rag-benchmark serve` and reopen its launch URL.");
  }
  if (!response.ok) throw await parseError(response);
  return (await response.json()) as T;
}

export async function apiPost<T>(
  path: string,
  body: unknown,
  signal?: AbortSignal,
  idempotencyKey?: string,
): Promise<T> {
  const headers: Record<string, string> = {
    Accept: "application/json",
    "Content-Type": "application/json",
    ...authHeaders(),
  };
  if (idempotencyKey) headers["Idempotency-Key"] = idempotencyKey;
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method: "POST",
      headers,
      body: JSON.stringify(body),
      signal,
      cache: "no-store",
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError(0, "ENGINE_UNREACHABLE", "The local engine is not reachable. Start it with `copilot-rag-benchmark serve` and reopen its launch URL.");
  }
  if (!response.ok) throw await parseError(response);
  return (await response.json()) as T;
}

const pendingIdempotencyKeys = new Map<string, string>();
let idempotencyKeySequence = 0;

function makeIdempotencyKey(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `ui-${crypto.randomUUID()}`;
  }
  idempotencyKeySequence += 1;
  return `ui-${Date.now().toString(36)}-${idempotencyKeySequence}`;
}

export function clearPendingIdempotencyKeys(): void {
  pendingIdempotencyKeys.clear();
}

/**
 * Reuse one Idempotency-Key for retries of the same exact submission. A
 * network failure may happen after the server created the run, so retrying
 * must not use a fresh key. A confirmed success clears the key so an
 * intentional new submission of the same payload creates a new run.
 */
async function apiPostWithIdempotency<T>(path: string, body: unknown, signal?: AbortSignal): Promise<T> {
  const fingerprint = `${path}\n${JSON.stringify(body)}`;
  let key = pendingIdempotencyKeys.get(fingerprint);
  if (!key) {
    key = makeIdempotencyKey();
    pendingIdempotencyKeys.set(fingerprint, key);
  }
  try {
    const result = await apiPost<T>(path, body, signal, key);
    pendingIdempotencyKeys.delete(fingerprint);
    return result;
  } catch (error) {
    // Keep the key after a network failure (the server may have committed the
    // run) and after an in-progress claim. Deterministic 4xx validation
    // failures did not create a replayable row, so release the cached key.
    if (error instanceof ApiError && error.status > 0 && error.code !== "IDEMPOTENCY_IN_PROGRESS") {
      pendingIdempotencyKeys.delete(fingerprint);
    }
    throw error;
  }
}

export const api = {
  workspaceStatus: (signal?: AbortSignal) => apiGet<WorkspaceStatus>("/workspace/status", signal),
  initializeWorkspace: (
    payload: { seed_demo: boolean; seed?: number },
    signal?: AbortSignal,
  ) => apiPost<WorkspaceInitializeResult>("/workspace/initialize", payload, signal),
  createDemoDataset: (signal?: AbortSignal) =>
    apiPost<DemoDatasetResult>("/workspace/demo-dataset", {}, signal),
  overview: (signal?: AbortSignal) => apiGet<Overview>("/overview", signal),
  datasets: (signal?: AbortSignal) =>
    apiGet<{ ok: boolean; datasets: DatasetSummary[] }>("/datasets", signal),
  dataset: (id: string, version: string | null, signal?: AbortSignal) => {
    const versionQuery = version ? `?version=${encodeURIComponent(version)}` : "";
    return apiGet<DatasetDetail>(`/datasets/${encodeURIComponent(id)}${versionQuery}`, signal);
  },
  datasetHistory: (id: string, version: string | null, signal?: AbortSignal) => {
    const versionQuery = version ? `?version=${encodeURIComponent(version)}` : "";
    return apiGet<DatasetHistory>(`/datasets/${encodeURIComponent(id)}/history${versionQuery}`, signal);
  },
  generateSyntheticDataset: (payload: SyntheticDatasetGenerationRequest, signal?: AbortSignal) =>
    apiPost<SyntheticDatasetGenerationResult>("/datasets/generate", payload, signal),
  importDataset: (dataset: Record<string, unknown>, replace = false, signal?: AbortSignal) =>
    apiPost<DatasetImportResult>("/datasets/import", { dataset, replace }, signal),
  datasetExportText: async (datasetId: string, version: string | null, signal?: AbortSignal): Promise<string> => {
    const headers = { Accept: "application/json", ...authHeaders() };
    const versionQuery = version ? `?version=${encodeURIComponent(version)}` : "";
    let response: Response;
    try {
      response = await fetch(`/api/datasets/${encodeURIComponent(datasetId)}/export${versionQuery}`, {
        method: "GET",
        headers,
        signal,
        cache: "no-store",
      });
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") throw error;
      throw new ApiError(0, "ENGINE_UNREACHABLE", "The local engine is not reachable.");
    }
    if (!response.ok) throw await parseError(response);
    return await response.text();
  },
  datasetRevisionExportText: async (
    datasetId: string,
    version: string,
    revision: string,
    signal?: AbortSignal,
  ): Promise<string> => {
    const headers = { Accept: "application/json", ...authHeaders() };
    let response: Response;
    try {
      response = await fetch(
        `/api/datasets/${encodeURIComponent(datasetId)}/export?version=${encodeURIComponent(version)}&revision=${encodeURIComponent(revision)}`,
        { method: "GET", headers, signal, cache: "no-store" },
      );
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") throw error;
      throw new ApiError(0, "ENGINE_UNREACHABLE", "The local engine is not reachable.");
    }
    if (!response.ok) throw await parseError(response);
    return await response.text();
  },
  providers: (signal?: AbortSignal) =>
    apiGet<{ ok: boolean; providers: ProviderDefinition[] }>("/providers", signal),
  runs: (
    signal?: AbortSignal,
    options?: { limit?: number; q?: string; cursor?: string | null },
  ) => {
    const params = new URLSearchParams();
    if (options?.limit !== undefined) params.set("limit", String(options.limit));
    if (options?.q) params.set("q", options.q);
    if (options?.cursor) params.set("cursor", options.cursor);
    const suffix = params.size ? `?${params.toString()}` : "";
    return apiGet<{
      ok: boolean;
      runs: RunListItem[];
      next_cursor?: string | null;
      limit?: number;
      search?: string | null;
    }>(`/runs${suffix}`, signal);
  },
  run: (runId: string, signal?: AbortSignal) =>
    apiGet<RunDetail>(`/runs/${encodeURIComponent(runId)}`, signal),
  runThresholdSensitivity: (runId: string, signal?: AbortSignal) =>
    apiGet<ThresholdSensitivityResponse>(
      `/runs/${encodeURIComponent(runId)}/threshold-sensitivity`,
      signal,
    ),
  queryDetail: (runId: string, queryId: string, signal?: AbortSignal) =>
    apiGet<QueryDetail>(
      `/runs/${encodeURIComponent(runId)}/queries/${encodeURIComponent(queryId)}`,
      signal,
    ),
  job: (jobId: string, signal?: AbortSignal) =>
    apiGet<{ ok: boolean; job: QueryJob }>(`/jobs/${encodeURIComponent(jobId)}`, signal),
  compare: (
    params: {
      leftRun: string;
      leftProvider: string;
      rightRun: string;
      rightProvider: string;
      gateMetric?: string;
      maxDrop?: number;
      powerSimulation?: boolean;
      equivalenceMargin?: number;
      clusterBy?: "category";
    },
    signal?: AbortSignal,
  ) => {
    const query = new URLSearchParams({
      left_run: params.leftRun,
      left_provider: params.leftProvider,
      right_run: params.rightRun,
      right_provider: params.rightProvider,
    });
    if (params.gateMetric) query.set("gate_metric", params.gateMetric);
    if (params.maxDrop !== undefined) query.set("max_drop", String(params.maxDrop));
    if (params.powerSimulation) query.set("power_simulation", "1");
    if (params.equivalenceMargin !== undefined) {
      query.set("equivalence_margin", String(params.equivalenceMargin));
    }
    if (params.clusterBy) query.set("cluster_by", params.clusterBy);
    return apiGet<CompareResponse>(`/compare?${query.toString()}`, signal);
  },
  preflight: (payload: BenchmarkPayload, signal?: AbortSignal) =>
    apiPost<PreflightResponse>("/benchmarks/preflight", payload, signal),
  startBenchmark: (payload: BenchmarkPayload, signal?: AbortSignal) =>
    apiPostWithIdempotency<{ ok: boolean; run_id: string; job_id: string; status: string; run_status: string }>(
      "/benchmarks",
      payload,
      signal,
    ),
  controlRun: (runId: string, action: "pause" | "cancel" | "resume") =>
    apiPost<{ ok: boolean; run_id: string; status?: string; job_id?: string }>(
      `/runs/${encodeURIComponent(runId)}/${action}`,
      {},
    ),
  retryFailed: (runId: string) =>
    apiPostWithIdempotency<{
      ok: boolean;
      run_id: string;
      source_run_id: string;
      job_id: string;
      status: string;
      run_status: string;
      query_ids: string[];
      query_count: number;
      provider_calls: number;
    }>(`/runs/${encodeURIComponent(runId)}/retry-failed`, {}),
  answerEvaluations: (runId: string, signal?: AbortSignal) =>
    apiGet<{ ok: boolean; run_id: string; evaluations: AnswerEvaluationListItem[] }>(
      `/runs/${encodeURIComponent(runId)}/answer-evaluations`,
      signal,
    ),
  answerEvaluation: (evaluationId: string, signal?: AbortSignal) =>
    apiGet<{ ok: boolean; evaluation: AnswerEvaluationDetail }>(
      `/answer-evaluations/${encodeURIComponent(evaluationId)}`,
      signal,
    ),
  judgeEvaluations: (runId: string, signal?: AbortSignal) =>
    apiGet<{ ok: boolean; run_id: string; evaluations: JudgeEvaluationListItem[] }>(
      `/runs/${encodeURIComponent(runId)}/judge-evaluations`,
      signal,
    ),
  judgeEvaluation: (evaluationId: string, signal?: AbortSignal) =>
    apiGet<{ ok: boolean; evaluation: JudgeEvaluationDetail }>(
      `/judge-evaluations/${encodeURIComponent(evaluationId)}`,
      signal,
    ),
  createJudgeEvaluation: (
    runId: string,
    payload: JudgeEvaluationCreationRequest,
    signal?: AbortSignal,
  ) =>
    apiPost<JudgeEvaluationCreationResponse>(
      `/runs/${encodeURIComponent(runId)}/judge-evaluations`,
      payload,
      signal,
    ),
  judgeOverrideReport: (evaluationId: string, signal?: AbortSignal) =>
    apiGet<JudgeOverrideReport>(
      `/judge-evaluations/${encodeURIComponent(evaluationId)}/overrides`,
      signal,
    ),
  createJudgeOverride: (
    evaluationId: string,
    payload: JudgeOverrideCreateRequest,
    signal?: AbortSignal,
  ) =>
    apiPost<{ ok: boolean; override: JudgeOverrideRecord; effective: JudgeOverrideReport }>(
      `/judge-evaluations/${encodeURIComponent(evaluationId)}/overrides`,
      payload,
      signal,
    ),
  evaluateAnswers: (runId: string, payload: AnswerEvaluationRequest, signal?: AbortSignal) =>
    apiPost<{ ok: boolean; evaluation: AnswerEvaluationDetail }>(
      `/runs/${encodeURIComponent(runId)}/answer-evaluations`,
      payload,
      signal,
    ),
  generateExtractiveAnswers: (
    runId: string,
    payload: ExtractiveAnswerGenerationRequest,
    signal?: AbortSignal,
  ) =>
    apiPost<ExtractiveAnswerGenerationResult>(
      `/runs/${encodeURIComponent(runId)}/extractive-answers`,
      payload,
      signal,
    ),
  cancelLlmRequest: (requestId: string, signal?: AbortSignal) =>
    apiPost<{ ok: boolean; request_id: string; cancel_requested: boolean }>(
      `/llm-requests/${encodeURIComponent(requestId)}/cancel`,
      {},
      signal,
    ),
  generateLlmAnswers: (
    runId: string,
    payload: LLMAnswerGenerationRequest,
    signal?: AbortSignal,
  ) =>
    apiPost<LLMAnswerGenerationResult>(
      `/runs/${encodeURIComponent(runId)}/llm-answers`,
      payload,
      signal,
    ),
  reportText: async (runId: string, format: string, signal?: AbortSignal): Promise<string> => {
    const headers = { Accept: "*/*", ...authHeaders() };
    let response: Response;
    try {
      response = await fetch(`/api/runs/${encodeURIComponent(runId)}/report?format=${encodeURIComponent(format)}`, {
        method: "GET",
        headers,
        signal,
        cache: "no-store",
      });
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") throw error;
      throw new ApiError(0, "ENGINE_UNREACHABLE", "The local engine is not reachable.");
    }
    if (!response.ok) throw await parseError(response);
    return await response.text();
  },
};

export function formatApiError(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return "Something unexpected went wrong.";
}
