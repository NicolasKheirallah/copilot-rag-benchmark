import { Button } from "@fluentui/react-components";
import {
  ArrowDownloadRegular,
  BeakerRegular,
  BookRegular,
  PlayCircleRegular,
} from "@fluentui/react-icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState } from "react";
import type { ChangeEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api, formatApiError } from "../api/client";
import { useElapsedSeconds } from "../lib/useElapsedSeconds";
import type {
  AnswerCitationResolution,
  AnswerEvaluationDetail,
  AnswerEvaluationListItem,
  AnswerEvaluationResult,
  AnswerMetricSummary,
  JudgeEvaluationDetail,
  JudgeEvaluationListItem,
  JudgeEvaluationSummary,
  JudgeOverrideRecord,
  JudgeOverrideReport,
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
import { formatDateTime } from "../lib/format";

const MAX_ANSWER_FILE_BYTES = 1_500_000;

async function readFileText(file: File): Promise<string> {
  if (typeof file.text === "function") return await file.text();
  return await new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(typeof reader.result === "string" ? reader.result : "");
    reader.onerror = () => reject(reader.error ?? new Error("Could not read the JSON answer-artifact file."));
    reader.readAsText(file);
  });
}

function scoreText(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "undefined";
  return value.toFixed(3);
}

function intervalText(metric: AnswerMetricSummary): string {
  if (metric.ci_low === null || metric.ci_high === null) return "not estimated";
  return `[${scoreText(metric.ci_low)}, ${scoreText(metric.ci_high)}]`;
}

function citationText(citation: AnswerCitationResolution): string {
  let text: string;
  if (!citation.in_context) {
    text = `rank ${citation.hit_rank} · out of context`;
  } else if (citation.document_id === null) {
    text = `rank ${citation.hit_rank} · in context · unmapped document`;
  } else if (citation.judged_grade === null) {
    text = `rank ${citation.hit_rank} · in context · unjudged · ${citation.document_id}`;
  } else {
    text = `rank ${citation.hit_rank} · in context · grade ${citation.judged_grade} (${
      citation.judged_relevant ? "relevant" : "below threshold"
    }) · ${citation.document_id}`;
  }
  if (citation.quote_supplied) {
    text += ` · quote ${
      citation.quote_matched === true
        ? "matched"
        : citation.quote_matched === false
          ? "not matched"
          : "not evaluated"
    }`;
  }
  return text;
}

function toListItem(evaluation: AnswerEvaluationDetail): AnswerEvaluationListItem {
  const result = evaluation.result;
  return {
    id: evaluation.id,
    run_id: evaluation.run_id,
    provider_id: evaluation.provider_id,
    evaluator_id: evaluation.evaluator_id,
    evaluator_version: evaluation.evaluator_version,
    answers_sha256: evaluation.answers_sha256,
    created_at: evaluation.created_at,
    evaluation_id: result.evaluation_id,
    evaluated_at: result.evaluated_at,
    summary: result.summary,
    coverage: result.coverage,
    provider: result.provider,
    answer_artifact: result.answer_artifact,
    evaluator: {
      id: result.evaluator.id,
      name: result.evaluator.name,
      version: result.evaluator.version,
      kind: result.evaluator.kind,
    },
  };
}

function downloadJsonFile(value: unknown, filename: string): void {
  const blob = new Blob([`${JSON.stringify(value, null, 2)}\n`], {
    type: "application/json;charset=utf-8",
  });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function downloadEvaluationJson(result: AnswerEvaluationResult): void {
  downloadJsonFile(result, `answer-evaluation-${result.evaluation_id}.json`);
}

interface GeneratedAnswerPreview {
  queryId: string;
  status: string;
  answerText: string;
  claims: Array<{
    text: string;
    quote: string;
    hitRank: number;
    citations: Array<{ hitRank: number; quote: string }>;
  }>;
}

function previewGeneratedAnswers(document: Record<string, unknown>): GeneratedAnswerPreview[] {
  const rawAnswers = Array.isArray(document.answers) ? document.answers : [];
  return rawAnswers.map((value) => {
    const answer = value as {
      query_id?: unknown;
      status?: unknown;
      answer_text?: unknown;
      claims?: Array<{
        text?: unknown;
        citations?: Array<{ hit_rank?: unknown; quote?: unknown }>;
      }>;
    };
    const claims = Array.isArray(answer.claims)
      ? answer.claims.map((claim) => {
          const citation = claim.citations?.[0];
          const citations = (claim.citations ?? [])
            .map((item) => ({
              hitRank: typeof item.hit_rank === "number" ? item.hit_rank : 0,
              quote: typeof item.quote === "string" ? item.quote : "",
            }))
            .filter((item) => item.hitRank > 0);
          return {
            text: typeof claim.text === "string" ? claim.text : "",
            quote: typeof citation?.quote === "string" ? citation.quote : "",
            hitRank: typeof citation?.hit_rank === "number" ? citation.hit_rank : 0,
            citations,
          };
        })
      : [];
    return {
      queryId: typeof answer.query_id === "string" ? answer.query_id : "",
      status: typeof answer.status === "string" ? answer.status : "answered",
      answerText: typeof answer.answer_text === "string" ? answer.answer_text : "",
      claims: claims.filter((claim) => Boolean(claim.text)),
    };
  });
}

function EvaluationResultPanel({
  evaluation,
  queryTextById,
}: {
  evaluation: AnswerEvaluationDetail;
  queryTextById: Map<string, string>;
}) {
  const result = evaluation.result;
  const coverage = result.coverage;
  return (
    <section className="panel" aria-labelledby="lab-result-heading">
      <SectionHeader
        title="Stored answer evaluation"
        note={`${evaluation.evaluator_id} · v${evaluation.evaluator_version} · ${formatDateTime(
          evaluation.created_at,
        )}`}
        actions={
          <Button
            appearance="secondary"
            icon={<ArrowDownloadRegular />}
            onClick={() => downloadEvaluationJson(result)}
          >
            Download evaluation JSON
          </Button>
        }
      />
      <span className="sr-only" id="lab-result-heading">
        Stored answer evaluation
      </span>
      <div className="row-wrap lab-result-meta">
        <ToneBadge tone="brand">{result.provider.name}</ToneBadge>
        <ToneBadge tone={coverage.partial ? "warning" : "success"}>
          {coverage.partial ? "Partial coverage" : "Full coverage"}
        </ToneBadge>
        <span className="small muted">
          {coverage.evaluated_queries} of {coverage.expected_queries} selected queries evaluated
        </span>
        <span className="small muted">K={result.run.k}</span>
        <span className="small muted">Relevance threshold={result.run.relevance_threshold}</span>
        <span className="small muted">Answers supplied: {result.answer_artifact.answers_supplied}</span>
      </div>
      <p className="small muted lab-record-line">
        Evaluation <code>{evaluation.id}</code>
        <span aria-hidden> · </span>
        Answer artifact SHA-256{" "}
        <code title={result.answer_artifact.answers_sha256}>
          {result.answer_artifact.answers_sha256.slice(0, 16)}…
        </code>
        <span aria-hidden> · </span>
        Run <code>{result.run.id}</code>
      </p>
      {coverage.partial ? (
        <details className="lab-details">
          <summary>
            Partial coverage details ({coverage.missing_answer_ids.length} missing answers,{" "}
            {coverage.missing_retrieval_ids.length} missing retrieval contexts)
          </summary>
          <p className="small">
            Only the intersection was evaluated. These selected query ids are absent from the supplied answer
            artifact: {coverage.missing_answer_ids.length ? coverage.missing_answer_ids.join(", ") : "none"}.
          </p>
          <p className="small">
            These selected query ids have no completed retrieval context for this provider:{" "}
            {coverage.missing_retrieval_ids.length ? coverage.missing_retrieval_ids.join(", ") : "none"}.
          </p>
        </details>
      ) : null}
      <div className="table-wrap">
        <table className="data-table">
          <caption className="sr-only">
            Per-metric deterministic answer evaluation summary, with macro mean, seeded bootstrap confidence
            interval, valid n and missing count.
          </caption>
          <thead>
            <tr>
              <th scope="col">Metric</th>
              <th scope="col" className="num">
                Mean
              </th>
              <th scope="col" className="num">
                95% bootstrap CI
              </th>
              <th scope="col" className="num">
                n
              </th>
              <th scope="col" className="num">
                Missing
              </th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(result.summary.metrics).map(([key, metric]) => (
              <tr key={key}>
                <td>
                  <span className="lab-metric-label">{metric.label}</span>
                  <span className="small muted lab-metric-definition">{metric.definition}</span>
                </td>
                <td className="num">{scoreText(metric.mean)}</td>
                <td className="num">{intervalText(metric)}</td>
                <td className="num">{metric.n}</td>
                <td className="num">{metric.missing}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="small muted">
        Macro means over evaluated answers with a defined value. Intervals are seeded percentile bootstrap
        confidence intervals over evaluated answers and describe answer-sampling variability only. An undefined
        metric is shown as undefined, never imputed zero. Statuses: {result.summary.status_counts.answered}{" "}
        answered, {result.summary.status_counts.abstained} abstained.
      </p>
      <InlineNotice intent="info" title="Read these numbers as structural and lexical signals">
        Citation in-context and judged-relevant rates use the recorded hit ranks and qrels. Quote matching tests
        normalized token containment in the cited hit. Reference token F1 and exact match compare normalized
        answer tokens with the query's expected answer. None of these is claim entailment, semantic
        groundedness, faithfulness, answer relevance, or an LLM-judge score.
      </InlineNotice>
      <details className="lab-details">
        <summary>Evaluator identity, producer metadata and limitations</summary>
        <p className="small">
          Evaluator <code>{result.evaluator.id}</code> v{result.evaluator.version}: {result.evaluator.name}.
          Answer artifact schema {result.answer_artifact.schema_version}; caller-supplied producer metadata:{" "}
          <code>{JSON.stringify(result.answer_artifact.producer)}</code>. Producer metadata is not verified by
          the engine.
        </p>
        <ul className="lab-detail-list">
          {result.limitations.map((limitation) => (
            <li key={limitation}>{limitation}</li>
          ))}
        </ul>
      </details>
      <h3 className="lab-subheading">Per-query results ({result.results.length})</h3>
      <p className="small muted">
        Expand a query to inspect claim ids, citation ranks, qrel grades, quote matches and document ids. Claim
        text is not included in this evaluation result; only claim ids and their citation resolution are stored.
      </p>
      <div className="lab-query-list">
        {result.results.map((item) => (
          <details className="lab-query-details" key={item.query_id}>
            <summary>
              <span className="lab-query-name">{queryTextById.get(item.query_id) ?? item.query_id}</span>
              <span className="lab-query-metrics small muted">
                {item.status} · citations in context {scoreText(item.metrics.citation_in_context_rate)} ·
                relevant {scoreText(item.metrics.citation_relevant_rate)} · reference F1{" "}
                {scoreText(item.metrics.reference_token_f1)}
              </span>
            </summary>
            <div className="lab-query-body">
              <p className="small muted">
                <code>{item.query_id}</code> · {item.diagnostics.claims_total} claims ·{" "}
                {item.diagnostics.citation_occurrences} citation occurrences ·{" "}
                {item.diagnostics.citations_in_context} in context · {item.diagnostics.citations_relevant}{" "}
                judged relevant
              </p>
              {item.claims.length === 0 ? (
                <p className="small">
                  No claims or citations were supplied for this answer. Claim citation metrics are undefined,
                  not zero.
                </p>
              ) : (
                <ul className="lab-claim-list">
                  {item.claims.map((claim) => (
                    <li key={claim.claim_id}>
                      <code>{claim.claim_id}</code>
                      {claim.citations.length === 0 ? (
                        <span className="small muted"> · no citations</span>
                      ) : (
                        <ul>
                          {claim.citations.map((citation) => (
                            <li key={`${claim.claim_id}-${citation.hit_rank}`} className="small">
                              {citationText(citation)}
                            </li>
                          ))}
                        </ul>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </details>
        ))}
      </div>
    </section>
  );
}

function isAbortError(error: unknown): boolean {
  return typeof error === "object" && error !== null && (error as { name?: unknown }).name === "AbortError";
}

export function EvaluationLabPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [selectedRunId, setSelectedRunId] = useState("");
  const [providerId, setProviderId] = useState("");
  const [selectedEvaluationId, setSelectedEvaluationId] = useState("");
  const [answersDocument, setAnswersDocument] = useState<Record<string, unknown> | null>(null);
  const [answersFileName, setAnswersFileName] = useState("");
  const [answersError, setAnswersError] = useState("");
  const [allowPartial, setAllowPartial] = useState(false);
  const [answersSource, setAnswersSource] = useState<"file" | "extractive" | "llm" | "">("");
  const [maxClaims, setMaxClaims] = useState(2);
  const [maxQuoteChars, setMaxQuoteChars] = useState(400);
  const [llmEndpoint, setLlmEndpoint] = useState("");
  const [llmModel, setLlmModel] = useState("");
  const [llmConsent, setLlmConsent] = useState(false);
  const [llmTemperature, setLlmTemperature] = useState(0);
  const [llmMaxTokens, setLlmMaxTokens] = useState(900);
  const [judgeEndpoint, setJudgeEndpoint] = useState("");
  const [judgeModel, setJudgeModel] = useState("");
  const [judgeRepeats, setJudgeRepeats] = useState(1);
  const [judgeConsent, setJudgeConsent] = useState(false);
  const [judgePreferredId, setJudgePreferredId] = useState("");
  const fileInputRef = useRef<HTMLInputElement>(null);
  const fileReadGeneration = useRef(0);

  const runsQuery = useQuery({
    queryKey: ["runs"],
    queryFn: ({ signal }) => api.runs(signal),
  });
  const eligibleRuns = useMemo(
    () => (runsQuery.data?.runs ?? []).filter((run) => run.completed_items > 0),
    [runsQuery.data],
  );
  useEffect(() => {
    if (!eligibleRuns.length) {
      if (selectedRunId) setSelectedRunId("");
      return;
    }
    if (selectedRunId && eligibleRuns.some((run) => run.id === selectedRunId)) return;
    setSelectedRunId(eligibleRuns[0].id);
  }, [eligibleRuns, selectedRunId]);

  const runQuery = useQuery({
    queryKey: ["run", selectedRunId],
    queryFn: ({ signal }) => api.run(selectedRunId, signal),
    enabled: Boolean(selectedRunId),
  });
  const providers = useMemo(() => runQuery.data?.providers ?? [], [runQuery.data]);
  const effectiveProviderId =
    providerId && providers.some((provider) => provider.provider_id === providerId)
      ? providerId
      : (providers[0]?.provider_id ?? "");

  const evaluationsQuery = useQuery({
    queryKey: ["answerEvaluations", selectedRunId],
    queryFn: ({ signal }) => api.answerEvaluations(selectedRunId, signal),
    enabled: Boolean(selectedRunId),
  });
  const evaluations = useMemo(() => evaluationsQuery.data?.evaluations ?? [], [evaluationsQuery.data]);
  useEffect(() => {
    if (!evaluations.length) {
      if (selectedEvaluationId) setSelectedEvaluationId("");
      return;
    }
    if (selectedEvaluationId && evaluations.some((evaluation) => evaluation.id === selectedEvaluationId)) return;
    setSelectedEvaluationId(evaluations[0].id);
  }, [evaluations, selectedEvaluationId]);

  const detailQuery = useQuery({
    queryKey: ["answerEvaluation", selectedEvaluationId],
    queryFn: ({ signal }) => api.answerEvaluation(selectedEvaluationId, signal),
    enabled: Boolean(selectedEvaluationId),
  });
  const queryTextById = useMemo(
    () => new Map((runQuery.data?.query_results ?? []).map((row): [string, string] => [row.query_id, row.text])),
    [runQuery.data],
  );

  const llmAbortController = useRef<AbortController | null>(null);
  const judgeAbortController = useRef<AbortController | null>(null);
  const llmRequestId = useRef<string | null>(null);
  const judgeRequestId = useRef<string | null>(null);

  const evaluationMutation = useMutation({
    mutationFn: (variables: {
      runId: string;
      providerId: string;
      document: Record<string, unknown>;
      allowPartial: boolean;
    }) =>
      api.evaluateAnswers(variables.runId, {
        provider_id: variables.providerId,
        answers: variables.document,
        allow_partial: variables.allowPartial,
      }),
    onSuccess: (response, variables) => {
      const created = response.evaluation;
      queryClient.setQueryData(["answerEvaluation", created.id], response);
      queryClient.setQueryData<{
        ok: boolean;
        run_id: string;
        evaluations: AnswerEvaluationListItem[];
      }>(["answerEvaluations", variables.runId], (current) => {
        const item = toListItem(created);
        return {
          ok: true,
          run_id: variables.runId,
          evaluations: [item, ...(current?.evaluations ?? []).filter((entry) => entry.id !== item.id)],
        };
      });
      void queryClient.invalidateQueries({ queryKey: ["answerEvaluations", variables.runId] });
      void queryClient.invalidateQueries({ queryKey: ["report"] });
      setSelectedEvaluationId(created.id);
    },
  });

  const generationMutation = useMutation({
    mutationFn: (variables: {
      runId: string;
      providerId: string;
      maxClaims: number;
      maxQuoteChars: number;
      allowPartial: boolean;
    }) =>
      api.generateExtractiveAnswers(variables.runId, {
        provider_id: variables.providerId,
        max_claims: variables.maxClaims,
        max_quote_chars: variables.maxQuoteChars,
        allow_partial: variables.allowPartial,
      }),
    onSuccess: (response) => {
      fileReadGeneration.current += 1;
      setAnswersDocument(response.document);
      setAnswersFileName("");
      setAnswersSource("extractive");
      setAnswersError("");
      if (fileInputRef.current) fileInputRef.current.value = "";
      evaluationMutation.reset();
    },
  });

  const llmGenerationMutation = useMutation({
    mutationFn: async (variables: { runId: string; providerId: string }) => {
      const controller = new AbortController();
      const requestId = `lab-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
      llmAbortController.current = controller;
      llmRequestId.current = requestId;
      try {
        return await api.generateLlmAnswers(
          variables.runId,
          {
            request_id: requestId,
            provider_id: variables.providerId,
            endpoint: llmEndpoint.trim(),
            model: llmModel.trim(),
            allow_content_upload: llmConsent,
            temperature: llmTemperature,
            max_tokens: llmMaxTokens,
          },
          controller.signal,
        );
      } finally {
        if (llmAbortController.current === controller) llmAbortController.current = null;
      }
    },
    onSuccess: (response) => {
      fileReadGeneration.current += 1;
      setAnswersDocument(response.document);
      setAnswersFileName("");
      setAnswersSource("llm");
      setAnswersError("");
      if (fileInputRef.current) fileInputRef.current.value = "";
      generationMutation.reset();
      evaluationMutation.reset();
    },
  });

  const judgeCreationMutation = useMutation({
    mutationFn: async (variables: { runId: string; providerId: string; document: Record<string, unknown> }) => {
      const controller = new AbortController();
      const requestId = `lab-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
      judgeAbortController.current = controller;
      judgeRequestId.current = requestId;
      try {
        return await api.createJudgeEvaluation(
          variables.runId,
          {
            request_id: requestId,
            provider_id: variables.providerId,
            answers: variables.document,
            endpoint: judgeEndpoint.trim(),
            model: judgeModel.trim(),
            allow_content_upload: judgeConsent,
            repeats: judgeRepeats,
          },
          controller.signal,
        );
      } finally {
        if (judgeAbortController.current === controller) judgeAbortController.current = null;
      }
    },
    onSuccess: (response, variables) => {
      const created = response.evaluation;
      queryClient.setQueryData(["judgeEvaluation", created.id], response);
      queryClient.setQueryData<{ ok: boolean; run_id: string; evaluations: JudgeEvaluationListItem[] }>(
        ["judgeEvaluations", variables.runId],
        (current) => {
          if (!current) return current;
          return {
            ...current,
            evaluations: [created, ...current.evaluations.filter((item) => item.id !== created.id)],
          };
        },
      );
      void queryClient.invalidateQueries({ queryKey: ["judgeEvaluations", variables.runId] });
      void queryClient.invalidateQueries({ queryKey: ["report"] });
      setJudgePreferredId(created.id);
    },
  });

  useEffect(() => {
    fileReadGeneration.current += 1;
    setJudgeConsent(false);
    judgeCreationMutation.reset();
    setJudgePreferredId("");
  }, [answersDocument]);

  useEffect(() => {
    fileReadGeneration.current += 1;
    setAnswersDocument(null);
    setAnswersFileName("");
    setAnswersError("");
    setAnswersSource("");
    generationMutation.reset();
    llmGenerationMutation.reset();
    setLlmConsent(false);
    judgeCreationMutation.reset();
    setJudgeConsent(false);
    setJudgePreferredId("");
    evaluationMutation.reset();
  }, [selectedRunId]);

  useEffect(
    () => () => {
      fileReadGeneration.current += 1;
    },
    [],
  );

  async function handleFileChange(event: ChangeEvent<HTMLInputElement>): Promise<void> {
    const file = event.target.files?.[0];
    const generation = fileReadGeneration.current + 1;
    fileReadGeneration.current = generation;
    generationMutation.reset();
    llmGenerationMutation.reset();
    setLlmConsent(false);
    judgeCreationMutation.reset();
    setJudgeConsent(false);
    setJudgePreferredId("");
    evaluationMutation.reset();
    if (!file) {
      setAnswersDocument(null);
      setAnswersFileName("");
      setAnswersError("");
      setAnswersSource("");
      return;
    }
    setAnswersSource("");
    setAnswersFileName(file.name);
    if (file.size > MAX_ANSWER_FILE_BYTES) {
      setAnswersDocument(null);
      setAnswersError(
        "This file is larger than the 1.5 MB browser import limit. Choose a smaller answer-artifact JSON document.",
      );
      return;
    }
    try {
      const text = await readFileText(file);
      if (generation !== fileReadGeneration.current) return;
      const parsed: unknown = JSON.parse(text);
      if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) {
        throw new Error("The file must contain a JSON object with an answers array.");
      }
      setAnswersDocument(parsed as Record<string, unknown>);
      setAnswersSource("file");
      setAnswersError("");
    } catch (error) {
      if (generation !== fileReadGeneration.current) return;
      setAnswersDocument(null);
      setAnswersError(error instanceof Error ? error.message : "Could not read the JSON answer-artifact file.");
    }
  }

  function handleProviderChange(nextProviderId: string): void {
    setProviderId(nextProviderId);
    llmGenerationMutation.reset();
    setLlmConsent(false);
    judgeCreationMutation.reset();
    setJudgeConsent(false);
    setJudgePreferredId("");
    if (answersSource === "extractive" || answersSource === "llm") {
      setAnswersDocument(null);
      setAnswersSource("");
      setAnswersError("");
      generationMutation.reset();
      evaluationMutation.reset();
    }
  }

  const suppliedAnswerCount =
    answersDocument && Array.isArray(answersDocument.answers) ? answersDocument.answers.length : null;
  const selectedEvaluation = detailQuery.data?.evaluation ?? null;
  const canSubmit = Boolean(
    selectedRunId &&
      effectiveProviderId &&
      answersDocument &&
      !evaluationMutation.isPending &&
      !generationMutation.isPending &&
      !llmGenerationMutation.isPending &&
      !judgeCreationMutation.isPending,
  );
  const generatorInputsValid =
    Number.isInteger(maxClaims) &&
    maxClaims >= 1 &&
    maxClaims <= 5 &&
    Number.isInteger(maxQuoteChars) &&
    maxQuoteChars >= 20 &&
    maxQuoteChars <= 2000;
  const canGenerate = Boolean(
    selectedRunId &&
      effectiveProviderId &&
      generatorInputsValid &&
      !generationMutation.isPending &&
      !llmGenerationMutation.isPending &&
      !judgeCreationMutation.isPending &&
      !evaluationMutation.isPending,
  );
  const generatedPreviews = generationMutation.data
    ? previewGeneratedAnswers(generationMutation.data.document)
    : [];
  const llmInputsValid =
    llmEndpoint.trim().length > 0 &&
    llmModel.trim().length > 0 &&
    llmConsent &&
    Number.isFinite(llmTemperature) &&
    llmTemperature >= 0 &&
    llmTemperature <= 2 &&
    Number.isInteger(llmMaxTokens) &&
    llmMaxTokens >= 16 &&
    llmMaxTokens <= 4096;
  const canGenerateWithLlm = Boolean(
    selectedRunId &&
      effectiveProviderId &&
      llmInputsValid &&
      !generationMutation.isPending &&
      !llmGenerationMutation.isPending &&
      !judgeCreationMutation.isPending &&
      !evaluationMutation.isPending,
  );
  const llmGeneratedPreviews = llmGenerationMutation.data
    ? previewGeneratedAnswers(llmGenerationMutation.data.document)
    : [];
  const judgeFormValid =
    judgeEndpoint.trim().length > 0 &&
    judgeModel.trim().length > 0 &&
    Number.isInteger(judgeRepeats) &&
    judgeRepeats >= 1 &&
    judgeRepeats <= 10;
  const canCreateJudgeEvaluation = Boolean(
    selectedRunId &&
      effectiveProviderId &&
      answersDocument &&
      judgeFormValid &&
      judgeConsent &&
      !allowPartial &&
      !judgeCreationMutation.isPending &&
      !generationMutation.isPending &&
      !llmGenerationMutation.isPending &&
      !evaluationMutation.isPending,
  );

  function generateExtractiveAnswers(): void {
    if (!selectedRunId || !effectiveProviderId || !generatorInputsValid) return;
    setAnswersError("");
    llmGenerationMutation.reset();
    setLlmConsent(false);
    judgeCreationMutation.reset();
    setJudgeConsent(false);
    setJudgePreferredId("");
    generationMutation.mutate({
      runId: selectedRunId,
      providerId: effectiveProviderId,
      maxClaims,
      maxQuoteChars,
      allowPartial,
    });
  }

  function generateAnswersWithLlm(): void {
    if (!selectedRunId || !effectiveProviderId || !llmInputsValid) return;
    setAnswersError("");
    generationMutation.reset();
    judgeCreationMutation.reset();
    setJudgeConsent(false);
    setJudgePreferredId("");
    llmGenerationMutation.reset();
    llmGenerationMutation.mutate({ runId: selectedRunId, providerId: effectiveProviderId });
  }

  function createJudgeEvaluation(): void {
    if (!selectedRunId || !effectiveProviderId || !answersDocument || !canCreateJudgeEvaluation) return;
    llmGenerationMutation.reset();
    generationMutation.reset();
    judgeCreationMutation.reset();
    judgeCreationMutation.mutate({
      runId: selectedRunId,
      providerId: effectiveProviderId,
      document: answersDocument,
    });
  }

  function submitEvaluation(): void {
    if (!answersDocument || !answerInputIsUsable(answersDocument)) {
      setAnswersError(
        "Choose a JSON answer-artifact document with a top-level answers array before running the evaluation.",
      );
      return;
    }
    if (!selectedRunId || !effectiveProviderId) return;
    setAnswersError("");
    llmGenerationMutation.reset();
    judgeCreationMutation.reset();
    evaluationMutation.mutate({
      runId: selectedRunId,
      providerId: effectiveProviderId,
      document: answersDocument,
      allowPartial,
    });
  }

  const labRequestPending =
    generationMutation.isPending ||
    llmGenerationMutation.isPending ||
    judgeCreationMutation.isPending ||
    evaluationMutation.isPending;
  const longLlmRequestPending = llmGenerationMutation.isPending || judgeCreationMutation.isPending;
  const longLlmElapsedSeconds = useElapsedSeconds(longLlmRequestPending);

  useEffect(() => {
    if (!longLlmRequestPending) return;
    const handleBeforeUnload = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", handleBeforeUnload);
    return () => window.removeEventListener("beforeunload", handleBeforeUnload);
  }, [longLlmRequestPending]);

  function cancelLongLlmRequest(): void {
    const requestIds = [llmRequestId.current, judgeRequestId.current].filter((id): id is string => Boolean(id));
    llmAbortController.current?.abort();
    judgeAbortController.current?.abort();
    for (const requestId of requestIds) {
      void api.cancelLlmRequest(requestId).catch(() => undefined);
    }
  }

  return (
    <>
      <PageHeader
        eyebrow="Advanced evaluation"
        title="Evaluation Lab"
        subtitle="Evaluate imported, extractive, or opt-in LLM-generated answer artifacts against recorded retrieval evidence with deterministic metrics, and separately review opt-in uncalibrated judge estimates."
        actions={
          <Button appearance="secondary" icon={<BookRegular />} onClick={() => navigate("/reports")}>
            Open methodology reports
          </Button>
        }
      />
      <div className="stack">
        {longLlmRequestPending ? (
          <InlineNotice intent="info" title="Long-running LLM request in progress">
            <span role="status">
              A long-running LLM request is in progress. Navigating away does not cancel this request.
            </span>
            <span aria-hidden="true">{longLlmElapsedSeconds}s elapsed.</span>
            <div className="row" style={{ marginTop: 8 }}>
              <Button appearance="secondary" onClick={cancelLongLlmRequest}>
                Stop waiting for LLM request
              </Button>
              <span className="small muted">
                Stops waiting in this browser only. If this is a judge request, the server may still finish and
                save the judge evaluation. Otherwise the server may still finish generating answers, but this page
                will not use that response.
              </span>
            </div>
          </InlineNotice>
        ) : null}
        <section className="lab-hero" aria-labelledby="lab-heading">
          <div className="lab-hero-icon" aria-hidden>
            <BeakerRegular />
          </div>
          <div className="lab-hero-copy">
            <div className="row" style={{ marginBottom: 4 }}>
              <ToneBadge tone="warning">Experimental</ToneBadge>
              <ToneBadge tone="brand">Deterministic evaluator</ToneBadge>
            </div>
            <h2 id="lab-heading">Evaluate answer artifacts against recorded evidence.</h2>
            <p>
              This lab accepts a JSON answer-artifact document from a file, the offline extractive baseline, or an
              opt-in configured LLM endpoint for a run and provider. It resolves citations against that provider's recorded top-K context and
              qrels, checks optional quote containment, and compares normalized answer tokens with the query's
              expected answer. These are structural and lexical signals only. Opt-in judge estimates and a consent-gated
              judge creation panel appear below; this deterministic evaluator does not compute them.
            </p>
          </div>
        </section>

        <InlineNotice intent="warning" title="Deterministic checks and stored judge estimates are separate">
          The deterministic evaluator does not call an LLM and does not compute claim entailment, semantic
          groundedness, faithfulness, answer relevance, or any LLM-judge score. Its optional extractive baseline
          copies recorded evidence sentences into the answer-artifact contract (lexical extraction, not synthesis).
          Every deterministic result reports its evaluator identity, artifact hash, coverage and limitations
          alongside its metrics. Optional judge records shown below come from the opt-in CLI or the consent-gated judge form; they are
          uncalibrated model estimates and never enter deterministic metrics or rankings.
        </InlineNotice>

        {runsQuery.isError && runsQuery.data ? (
          <InlineNotice intent="warning" title="Evaluation Lab runs refresh interrupted">
            Showing the last loaded runs with recorded retrieval evidence; a background refresh failed.{" "}
            <Button size="small" appearance="subtle" onClick={() => void runsQuery.refetch()}>
              Retry
            </Button>
          </InlineNotice>
        ) : null}
        {runsQuery.isLoading ? (
          <LoadingBlock label="Loading runs with recorded retrieval evidence…" />
        ) : runsQuery.isError && !runsQuery.data ? (
          <ErrorBlock
            title="Could not load benchmark runs"
            message={formatApiError(runsQuery.error)}
            onRetry={() => void runsQuery.refetch()}
          />
        ) : eligibleRuns.length === 0 ? (
          <EmptyBlock
            icon={<BeakerRegular />}
            title="No run with completed retrieval evidence yet"
            action={
              <Button appearance="primary" icon={<PlayCircleRegular />} onClick={() => navigate("/benchmarks")}>
                Open benchmark builder
              </Button>
            }
          >
            Run a deterministic retrieval benchmark first. The Evaluation Lab then uses that run's recorded
            top-K hits and relevance judgments to evaluate imported answer artifacts.
          </EmptyBlock>
        ) : (
          <section className="panel" aria-labelledby="lab-workflow-heading">
            <SectionHeader
              title="Run an answer-artifact evaluation"
              note="Imported or extracted answers · recorded retrieval evidence · stored result"
            />
            <span className="sr-only" id="lab-workflow-heading">
              Run an answer-artifact evaluation
            </span>
            <div className="lab-workflow-grid">
              <div className="lab-form-stack">
                <div className="field-grid">
                  <div className="form-field">
                    <label htmlFor="lab-run">Run with retrieval evidence</label>
                    <select
                      id="lab-run"
                      className="native-select"
                      value={selectedRunId}
                      disabled={labRequestPending}
                      onChange={(event) => setSelectedRunId(event.target.value)}
                    >
                      {eligibleRuns.map((run) => (
                        <option key={run.id} value={run.id}>
                          {run.name} · {formatDateTime(run.created_at)}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="form-field">
                    <label htmlFor="lab-provider">Provider</label>
                    <select
                      id="lab-provider"
                      className="native-select"
                      value={effectiveProviderId}
                      disabled={!providers.length || labRequestPending}
                      onChange={(event) => handleProviderChange(event.target.value)}
                    >
                      {providers.length === 0 ? (
                        <option value="">
                          {runQuery.isLoading ? "Loading providers…" : "No providers in this run"}
                        </option>
                      ) : null}
                      {providers.map((provider) => (
                        <option key={provider.provider_id} value={provider.provider_id}>
                          {provider.name} ({provider.provider_id})
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                {runQuery.isError && runQuery.data ? (
                  <InlineNotice intent="warning" title="Run providers refresh interrupted">
                    Showing the last loaded run providers; a background refresh failed.{" "}
                    <Button
                      appearance="secondary"
                      size="small"
                      onClick={() => void runQuery.refetch()}
                    >
                      Retry
                    </Button>
                  </InlineNotice>
                ) : runQuery.isError ? (
                  <InlineNotice intent="error" title="Could not load this run's providers">
                    {formatApiError(runQuery.error)}{" "}
                    <Button
                      appearance="secondary"
                      size="small"
                      onClick={() => void runQuery.refetch()}
                    >
                      Retry
                    </Button>
                  </InlineNotice>
                ) : null}

                <section className="lab-card" aria-labelledby="lab-generator-heading">
                  <div className="row" style={{ marginBottom: 4, alignItems: "center" }}>
                    <ToneBadge tone="warning">Experimental</ToneBadge>
                    <h3 id="lab-generator-heading" style={{ margin: 0 }}>
                      Generate offline extractive baseline answers
                    </h3>
                  </div>
                  <p>
                    Build an answer-artifact document from this run and provider's recorded top-K hits without
                    an upload, provider call, LLM or judge request. It copies query-overlapping evidence sentences
                    as verbatim quotes with exact in-context citations, or abstains when no sentence shares a
                    content query term.
                  </p>
                  <p>
                    <strong>Lexical extraction only:</strong> structural citation and quote metrics for generated
                    claims are satisfied by construction and are not answer-quality evidence. Generated answers
                    are not stored until you evaluate them.
                  </p>
                  <div className="field-grid">
                    <div className="form-field">
                      <label htmlFor="lab-max-claims">Max extracted claims</label>
                      <input
                        id="lab-max-claims"
                        type="number"
                        min={1}
                        max={5}
                        step={1}
                        value={maxClaims}
                        onChange={(event) => setMaxClaims(Number(event.target.value))}
                      />
                    </div>
                    <div className="form-field">
                      <label htmlFor="lab-max-quote-chars">Max quote characters</label>
                      <input
                        id="lab-max-quote-chars"
                        type="number"
                        min={20}
                        max={2000}
                        step={20}
                        value={maxQuoteChars}
                        onChange={(event) => setMaxQuoteChars(Number(event.target.value))}
                      />
                    </div>
                  </div>
                  <div className="row">
                    <Button appearance="secondary" disabled={!canGenerate} onClick={generateExtractiveAnswers}>
                      {generationMutation.isPending
                        ? "Generating extractive answers…"
                        : "Generate extractive answers"}
                    </Button>
                    <span className="small muted">
                      {generatorInputsValid
                        ? "Uses this provider and the partial-coverage toggle below."
                        : "Claims 1–5; quote chars 20–2000."}
                    </span>
                  </div>
                  {generationMutation.isError ? (
                    <InlineNotice intent="error" title="The extractive baseline could not be generated">
                      {formatApiError(generationMutation.error)}
                    </InlineNotice>
                  ) : null}
                  {generationMutation.isSuccess && generationMutation.data ? (
                    <>
                      <InlineNotice intent="success" title="Extractive baseline answers loaded">
                        Generated {generationMutation.data.summary.answers_generated} answers:{" "}
                        {generationMutation.data.summary.answered} answered,{" "}
                        {generationMutation.data.summary.abstained} abstained,{" "}
                        {generationMutation.data.summary.claims_generated} copied sentence claims.{" "}
                        {generationMutation.data.coverage.partial
                          ? `Partial coverage: ${generationMutation.data.coverage.missing_retrieval_ids.length} missing retrieval context(s) recorded.`
                          : "Full coverage."}{" "}
                        They are now in the answer-artifact slot below; choose Evaluate answers to store a
                        deterministic evaluation. Lexical extracts only—not LLM synthesis or a quality claim.
                      </InlineNotice>
                      <details className="lab-details">
                        <summary>Review generated answers ({generatedPreviews.length})</summary>
                        <div className="lab-generated-answers">
                          {generatedPreviews.map((answer) => (
                            <article className="lab-generated-answer" key={answer.queryId}>
                              <header>
                                <strong>{queryTextById.get(answer.queryId) ?? answer.queryId}</strong>
                                <span className="small muted">
                                  {answer.queryId} · {answer.status}
                                </span>
                              </header>
                              {answer.status === "abstained" ? (
                                <p className="small muted">
                                  No extracted sentence shared a content query term.
                                </p>
                              ) : (
                                <ul className="lab-claim-list">
                                  {answer.claims.map((claim, claimIndex) => (
                                    <li key={`${answer.queryId}-${claimIndex}`}>
                                      <span className="small muted">rank {claim.hitRank} · </span>
                                      {claim.text}
                                    </li>
                                  ))}
                                </ul>
                              )}
                            </article>
                          ))}
                        </div>
                      </details>
                      <div className="row">
                        <Button
                          appearance="secondary"
                          icon={<ArrowDownloadRegular />}
                          onClick={() =>
                            downloadJsonFile(generationMutation.data.document, "extractive-answers.json")
                          }
                        >
                          Download generated answers JSON
                        </Button>
                      </div>
                    </>
                  ) : null}
                </section>

                <section className="lab-card" aria-labelledby="lab-llm-generator-heading">
                  <div className="row" style={{ marginBottom: 4, alignItems: "center" }}>
                    <ToneBadge tone="warning">Experimental · consent required</ToneBadge>
                    <h3 id="lab-llm-generator-heading" style={{ margin: 0 }}>
                      Generate answers with a configured LLM endpoint
                    </h3>
                  </div>
                  <p>
                    Send this run and provider's selected questions and bounded recorded top-K evidence to one
                    OpenAI-compatible chat-completions endpoint. This is a separate optional producer: the page
                    sends content outside the local workspace only after you check the consent box below. Use a
                    loopback endpoint, or HTTPS plus a server environment key for a remote endpoint. The server
                    reads only <code>COPILOT_RAG_GENERATION_API_KEY</code>; this form never accepts a key.
                  </p>
                  <p>
                    <strong>Not a quality score:</strong> a valid response can still be wrong, biased or
                    prompt-injected. This flow makes one call per selected query, records no generation history
                    and does not auto-evaluate; the returned answers enter the answer-artifact slot for separate
                    deterministic evaluation. A 27-query model run can take time; this page shows elapsed time and
                    can stop waiting in this browser. That does not cancel server-side work.
                  </p>
                  <div className="field-grid">
                    <div className="form-field">
                      <label htmlFor="lab-llm-endpoint">LLM endpoint URL</label>
                      <input
                        id="lab-llm-endpoint"
                        type="url"
                        value={llmEndpoint}
                        placeholder="http://127.0.0.1:11434/v1/chat/completions"
                        disabled={labRequestPending}
                        onChange={(event) => {
                          setLlmEndpoint(event.target.value);
                          setLlmConsent(false);
                          llmGenerationMutation.reset();
                        }}
                        autoComplete="off"
                      />
                    </div>
                    <div className="form-field">
                      <label htmlFor="lab-llm-model">LLM model identifier</label>
                      <input
                        id="lab-llm-model"
                        type="text"
                        value={llmModel}
                        placeholder="your-answer-model"
                        disabled={labRequestPending}
                        onChange={(event) => {
                          setLlmModel(event.target.value);
                          llmGenerationMutation.reset();
                        }}
                        autoComplete="off"
                      />
                    </div>
                    <div className="form-field">
                      <label htmlFor="lab-llm-temperature">Temperature (0–2)</label>
                      <input
                        id="lab-llm-temperature"
                        type="number"
                        min={0}
                        max={2}
                        step={0.1}
                        value={llmTemperature}
                        disabled={labRequestPending}
                        onChange={(event) => {
                          setLlmTemperature(Number(event.target.value));
                          llmGenerationMutation.reset();
                        }}
                      />
                    </div>
                    <div className="form-field">
                      <label htmlFor="lab-llm-max-tokens">Max output tokens (16–4096)</label>
                      <input
                        id="lab-llm-max-tokens"
                        type="number"
                        min={16}
                        max={4096}
                        step={1}
                        value={llmMaxTokens}
                        disabled={labRequestPending}
                        onChange={(event) => {
                          setLlmMaxTokens(Number(event.target.value));
                          llmGenerationMutation.reset();
                        }}
                      />
                    </div>
                  </div>
                  <div className="form-field">
                    <label htmlFor="lab-llm-consent">
                      <input
                        id="lab-llm-consent"
                        type="checkbox"
                        checked={llmConsent}
                        disabled={labRequestPending}
                        onChange={(event) => setLlmConsent(event.target.checked)}
                      />{" "}
                      I confirm the selected questions and recorded evidence may be sent to this endpoint.
                    </label>
                  </div>
                  <div className="row">
                    <Button
                      appearance="secondary"
                      disabled={!canGenerateWithLlm}
                      onClick={generateAnswersWithLlm}
                    >
                      {llmGenerationMutation.isPending
                        ? "Generating LLM answers…"
                        : "Generate with LLM endpoint"}
                    </Button>
                    <span className="small muted">
                      {llmInputsValid
                        ? "Uses this run, provider and the current endpoint/model fields."
                        : "Enter an endpoint and model, then confirm consent."}
                    </span>
                  </div>
                  {llmGenerationMutation.isError ? (
                    isAbortError(llmGenerationMutation.error) ? (
                      <InlineNotice intent="info" title="Stopped waiting for LLM answer generation">
                        This browser stopped waiting. The server may still finish generating answers, but this page
                        will not use that response.
                      </InlineNotice>
                    ) : (
                      <InlineNotice intent="error" title="LLM answer generation failed">
                        {formatApiError(llmGenerationMutation.error)}
                      </InlineNotice>
                    )
                  ) : null}
                  {llmGenerationMutation.isSuccess && llmGenerationMutation.data ? (
                    <>
                      <InlineNotice intent="success" title="LLM-generated answers loaded">
                        Generated {llmGenerationMutation.data.coverage.generated_answers}/
                        {llmGenerationMutation.data.coverage.expected_queries} answers:{" "}
                        {llmGenerationMutation.data.details.filter((detail) => detail.answered).length} answered,{" "}
                        {llmGenerationMutation.data.details.filter((detail) => !detail.answered).length} abstained,{" "}
                        {llmGenerationMutation.data.details.reduce(
                          (sum, detail) => sum + detail.claims_generated,
                          0,
                        )}{" "}
                        generated claim(s). They are now in the answer-artifact slot below; choose Evaluate
                        answers to run the deterministic checks. The generated answer content is not stored until
                        you evaluate it; this is not a quality verdict.
                      </InlineNotice>
                      <details className="lab-details">
                        <summary>Review generated LLM answers ({llmGeneratedPreviews.length})</summary>
                        <div className="lab-generated-answers">
                          {llmGeneratedPreviews.map((answer) => (
                            <article className="lab-generated-answer" key={answer.queryId}>
                              <header>
                                <strong>{queryTextById.get(answer.queryId) ?? answer.queryId}</strong>
                                <span className="small muted">
                                  {answer.queryId} · {answer.status}
                                </span>
                              </header>
                              {answer.status === "abstained" ? (
                                <p className="small muted">The model abstained from this question.</p>
                              ) : (
                                <>
                                  <p>{answer.answerText}</p>
                                  <ul className="lab-claim-list">
                                    {answer.claims.map((claim, claimIndex) => (
                                      <li key={`${answer.queryId}-${claimIndex}`}>
                                        <span className="small muted">
                                          rank{" "}
                                          {claim.citations.map((citation) => citation.hitRank).join(", ") || "?"}{" "}
                                          ·{" "}
                                        </span>
                                        {claim.text}
                                      </li>
                                    ))}
                                  </ul>
                                </>
                              )}
                            </article>
                          ))}
                        </div>
                      </details>
                      <div className="row">
                        <Button
                          appearance="secondary"
                          icon={<ArrowDownloadRegular />}
                          onClick={() =>
                            downloadJsonFile(llmGenerationMutation.data.document, "llm-generated-answers.json")
                          }
                        >
                          Download LLM generated answers JSON
                        </Button>
                      </div>
                    </>
                  ) : null}
                </section>

                <div className="form-field">
                  <label htmlFor="lab-answers-file">Answer-artifact JSON</label>
                  <input
                    id="lab-answers-file"
                    ref={fileInputRef}
                    type="file"
                    accept=".json,application/json"
                    disabled={labRequestPending}
                    onChange={(event) => void handleFileChange(event)}
                    aria-describedby="lab-answers-hint"
                  />
                  <p className="form-hint" id="lab-answers-hint">
                    A <code>schema_version</code> 1.0 document with an <code>answers</code> array. See{" "}
                    <code>examples/answer-artifacts.example.json</code> in the repository. The document remains
                    local to this engine; its answer text is evaluated but not stored in the result.
                  </p>
                  {answersSource === "extractive" ? (
                    <p className="small">
                      Using <strong>generated extractive baseline answers</strong>
                      {suppliedAnswerCount !== null ? ` · ${suppliedAnswerCount} answer artifacts` : ""}. Evaluate
                      answers to store a deterministic result; the generated artifact itself is not stored.
                    </p>
                  ) : answersSource === "llm" ? (
                    <p className="small">
                      Using <strong>LLM-generated answers from the configured endpoint</strong>
                      {suppliedAnswerCount !== null ? ` · ${suppliedAnswerCount} answer artifacts` : ""}. Evaluate
                      answers to store a deterministic result; the generated artifact itself is not stored.
                    </p>
                  ) : answersFileName ? (
                    <p className="small">
                      Selected <strong>{answersFileName}</strong>
                      {suppliedAnswerCount !== null ? ` · ${suppliedAnswerCount} answer artifacts` : ""}
                    </p>
                  ) : null}
                </div>

                <label className="lab-checkbox">
                  <input
                    type="checkbox"
                    checked={allowPartial}
                    onChange={(event) => setAllowPartial(event.target.checked)}
                  />
                  <span>
                    <strong>Allow partial coverage</strong>
                    <span className="small muted">
                      Evaluate only the intersection of supplied answers and completed retrieval contexts, and
                      record missing ids explicitly. Without this, every selected query must be covered.
                    </span>
                  </span>
                </label>

                {answersError ? (
                  <InlineNotice intent="error" title="Check the answer-artifact file">
                    {answersError}
                  </InlineNotice>
                ) : null}
                {evaluationMutation.isError ? (
                  <InlineNotice intent="error" title="The evaluation could not be submitted">
                    {formatApiError(evaluationMutation.error)}
                  </InlineNotice>
                ) : null}

                <div className="row">
                  <Button
                    appearance="primary"
                    icon={<PlayCircleRegular />}
                    disabled={!canSubmit}
                    onClick={submitEvaluation}
                  >
                    {evaluationMutation.isPending ? "Evaluating answers…" : "Evaluate answers"}
                  </Button>
                  {!answersDocument ? (
                    <span className="small muted">
                      Choose a JSON answer-artifact file or generate the extractive baseline to enable evaluation.
                    </span>
                  ) : (
                    <span className="small muted">
                      The result is stored with this run and can be reopened below.
                    </span>
                  )}
                </div>
              </div>

              <aside className="lab-history" aria-label="Stored answer evaluations">
                <h3>Stored evaluations for this run</h3>
                {evaluationsQuery.isError && evaluationsQuery.data ? (
                  <InlineNotice intent="warning" title="Stored evaluations refresh interrupted">
                    Showing the last loaded stored evaluations; a background refresh failed.{" "}
                    <Button
                      appearance="secondary"
                      size="small"
                      onClick={() => void evaluationsQuery.refetch()}
                    >
                      Retry
                    </Button>
                  </InlineNotice>
                ) : null}
                {evaluationsQuery.isLoading ? (
                  <LoadingBlock label="Loading stored answer evaluations…" />
                ) : evaluationsQuery.isError && !evaluationsQuery.data ? (
                  <InlineNotice intent="error" title="Could not load stored evaluations">
                    {formatApiError(evaluationsQuery.error)}{" "}
                    <Button
                      appearance="secondary"
                      size="small"
                      onClick={() => void evaluationsQuery.refetch()}
                    >
                      Retry
                    </Button>
                  </InlineNotice>
                ) : evaluations.length === 0 ? (
                  <p className="small muted">
                    No evaluations are stored for this run yet. Submit an answer artifact to create the first
                    one.
                  </p>
                ) : (
                  <ul className="lab-history-list">
                    {evaluations.map((item) => (
                      <li key={item.id}>
                        <button
                          type="button"
                          className={`lab-history-item${item.id === selectedEvaluationId ? " is-selected" : ""}`}
                          aria-pressed={item.id === selectedEvaluationId}
                          onClick={() => setSelectedEvaluationId(item.id)}
                        >
                          <span className="lab-history-top">
                            <strong>{item.provider.name}</strong>
                            <span className="small muted">{formatDateTime(item.created_at)}</span>
                          </span>
                          <span className="small muted">
                            {item.summary.answers_evaluated} answers ·{" "}
                            {item.coverage.partial ? "partial coverage" : "full coverage"} · reference F1{" "}
                            {scoreText(item.summary.metrics.reference_token_f1?.mean)}
                          </span>
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </aside>
            </div>
          </section>
        )}

        {runsQuery.isSuccess && eligibleRuns.length > 0 && selectedEvaluationId ? (
          <>
            {detailQuery.isError && detailQuery.data ? (
              <InlineNotice intent="warning" title="Stored answer evaluation refresh interrupted">
                Showing the last loaded stored answer evaluation; a background refresh failed.{" "}
                <Button
                  appearance="secondary"
                  size="small"
                  onClick={() => void detailQuery.refetch()}
                >
                  Retry
                </Button>
              </InlineNotice>
            ) : null}
            {detailQuery.isLoading ? (
              <LoadingBlock label="Loading the stored answer evaluation…" />
            ) : detailQuery.isError && !detailQuery.data ? (
              <ErrorBlock
                title="Could not load this answer evaluation"
                message={formatApiError(detailQuery.error)}
                onRetry={() => void detailQuery.refetch()}
              />
            ) : selectedEvaluation ? (
              <EvaluationResultPanel evaluation={selectedEvaluation} queryTextById={queryTextById} />
            ) : null}
          </>
        ) : null}

        {runsQuery.isSuccess && eligibleRuns.length > 0 && selectedRunId ? (
          <section className="panel" aria-labelledby="lab-judge-create-heading">
            <SectionHeader
              title="Run the LLM judge on the loaded answer artifact (experimental)"
              note="Consent-gated API request · uncalibrated model estimate · requires full coverage"
            />
            <span className="sr-only" id="lab-judge-create-heading">
              Run the LLM judge on the loaded answer artifact (experimental)
            </span>
            <InlineNotice intent="warning" title="The judge is a model estimate, not ground truth">
              It scores the answer document currently loaded above for this run and provider. This is opt-in,
              uncalibrated judging of faithfulness and answer relevance, not deterministic citation metrics,
              correctness or a provider ranking.
            </InlineNotice>
            <p>
              The loaded answer artifact and recorded top-K evidence leave the local workspace only after you
              confirm consent below. Use a loopback endpoint, or HTTPS plus the server environment key for a
              remote endpoint. The form never accepts an API key. The judge needs every selected query to be
              covered; leave <strong>Allow partial coverage</strong> unchecked. A run of 27 answers at multiple
              repeats can take time; this page shows elapsed time and can stop waiting in this browser. If stopped,
              the server may still finish and save the judge evaluation.
            </p>
            <div className="field-grid">
              <div className="form-field">
                <label htmlFor="lab-judge-endpoint">Judge endpoint URL</label>
                <input
                  id="lab-judge-endpoint"
                  type="url"
                  value={judgeEndpoint}
                  placeholder="http://127.0.0.1:11434/v1/chat/completions"
                  disabled={labRequestPending}
                  onChange={(event) => {
                    setJudgeEndpoint(event.target.value);
                    setJudgeConsent(false);
                    judgeCreationMutation.reset();
                  }}
                  autoComplete="off"
                />
              </div>
              <div className="form-field">
                <label htmlFor="lab-judge-model">Judge model identifier</label>
                <input
                  id="lab-judge-model"
                  type="text"
                  value={judgeModel}
                  placeholder="your-judge-model"
                  disabled={labRequestPending}
                  onChange={(event) => {
                    setJudgeModel(event.target.value);
                    judgeCreationMutation.reset();
                  }}
                  autoComplete="off"
                />
              </div>
              <div className="form-field">
                <label htmlFor="lab-judge-repeats">Judge repeats (1–10)</label>
                <input
                  id="lab-judge-repeats"
                  type="number"
                  min={1}
                  max={10}
                  step={1}
                  value={judgeRepeats}
                  disabled={labRequestPending}
                  onChange={(event) => {
                    setJudgeRepeats(Number(event.target.value));
                    judgeCreationMutation.reset();
                  }}
                />
              </div>
            </div>
            <label className="lab-checkbox">
              <input
                type="checkbox"
                checked={judgeConsent}
                disabled={labRequestPending}
                onChange={(event) => setJudgeConsent(event.target.checked)}
              />
              <span>
                I confirm the loaded answer artifact, its claims and the recorded evidence may be sent to this
                judge endpoint.
              </span>
            </label>
            {!answersDocument ? (
              <p className="small muted">
                Load an answer-artifact document above before running the judge.
              </p>
            ) : null}
            {allowPartial ? (
              <p className="small muted">
                The judge requires full selected-query coverage. Uncheck Allow partial coverage to enable judging.
              </p>
            ) : null}
            <div className="row">
              <Button
                appearance="secondary"
                disabled={!canCreateJudgeEvaluation}
                onClick={createJudgeEvaluation}
              >
                {judgeCreationMutation.isPending
                  ? "Judging answers with the LLM endpoint…"
                  : "Run LLM judge on loaded answers"}
              </Button>
              <span className="small muted">
                {judgeFormValid
                  ? answersDocument
                    ? allowPartial
                      ? "Full coverage is required for the judge."
                      : judgeConsent
                        ? "Uses the current answer document, run and provider."
                        : "Confirm consent to enable the judge."
                    : "Load an answer-artifact document first."
                  : "Enter the judge endpoint, model and repeats 1–10."}
              </span>
            </div>
            {judgeCreationMutation.isError ? (
              isAbortError(judgeCreationMutation.error) ? (
                <InlineNotice intent="info" title="Stopped waiting for the judge request">
                  This browser stopped waiting. The server may still finish and save this judge evaluation. It may
                  appear in Stored LLM-judge estimates after the evaluation list refreshes.
                </InlineNotice>
              ) : (
                <InlineNotice intent="error" title="The judge evaluation could not be created">
                  {formatApiError(judgeCreationMutation.error)}
                </InlineNotice>
              )
            ) : null}
            {judgeCreationMutation.isSuccess && judgeCreationMutation.data ? (
              <InlineNotice intent="success" title="LLM-judge evaluation stored">
                Stored {judgeCreationMutation.data.evaluation.evaluation_id}. Judged{" "}
                {judgeCreationMutation.data.evaluation.summary.answers_evaluated} answers with{" "}
                {judgeCreationMutation.data.evaluation.summary.repeats_valid}/
                {judgeCreationMutation.data.evaluation.summary.repeats_planned} valid repeats. It is now selected in
                Stored LLM-judge estimates below; it remains an uncalibrated model estimate, not ground truth.
              </InlineNotice>
            ) : null}
          </section>
        ) : null}

        {runsQuery.isSuccess && eligibleRuns.length > 0 && selectedRunId ? (
          <StoredJudgeEstimates
            key={selectedRunId}
            runId={selectedRunId}
            queryTextById={queryTextById}
            focusId={judgePreferredId}
          />
        ) : null}

        <div className="lab-grid">
          <section className="lab-card" aria-labelledby="lab-inputs-heading">
            <h3 id="lab-inputs-heading">What the deterministic evaluator reads</h3>
            <ul>
              <li>
                <span>
                  <strong>Recorded hit context</strong>: the selected provider's stored top-K hits, in order. A
                  citation's <code>hit_rank</code> is 1-based within this context.
                </span>
              </li>
              <li>
                <span>
                  <strong>qrels and threshold</strong>: a cited in-context document is judged relevant when its
                  grade meets this run's threshold. That is a bibliographic proxy, not claim entailment.
                </span>
              </li>
              <li>
                <span>
                  <strong>Supplied claims, citations and quotes</strong>: the producer supplies them. The engine
                  does not generate answers or verify the caller's producer metadata.
                </span>
              </li>
              <li>
                <span>
                  <strong>Expected answer text</strong>: lexical token overlap and exact match only, after
                  NFKC and case-fold normalization. Abstentions score zero when a reference exists.
                </span>
              </li>
            </ul>
          </section>
          <section className="lab-card" aria-labelledby="lab-guardrails-heading">
            <h3 id="lab-guardrails-heading">Judge estimates remain uncalibrated and separate</h3>
            <ul>
              <li>
                <span>
                  <strong>Identity is recorded</strong>: model/provider, evaluator and prompt version, rubric,
                  temperature, raw outputs, timestamps, strict parse status and repeats are stored with each
                  opt-in judge result.
                </span>
              </li>
              <li>
                <span>
                  <strong>Consent is required</strong>: judge endpoints are called by the CLI or the consent-gated
                  API creation form only after explicit consent. This form has no API-key field; the server reads
                  the fixed environment key for remote endpoints, and stored estimates remain read-only here.
                </span>
              </li>
              <li>
                <span>
                  <strong>No calibration claim</strong>: no human calibration, independent human inter-rater
                  study, second-rubric sensitivity, claim extraction or separate semantic groundedness/completeness
                  metric exists. A claim-verdict Fleiss κ from repeated LLM calls is descriptive repeat consistency,
                  not human calibration. Prompt-level injection containment is not a security boundary; an LLM
                  judgment is an estimate, not ground truth.
                </span>
              </li>
            </ul>
          </section>
        </div>
        <div className="lab-footnote small muted">
          This is an unreleased deterministic slice plus separately labelled, uncalibrated judge records. It is
          not a provider leaderboard, and no composite score is derived. For full definitions, caveats and
          formulas, read the evaluation methodology and the repository quality scorecard.
        </div>
      </div>
    </>
  );
}

type JudgeAnnotationDraft = {
  reviewer: string;
  decision: "confirm" | "override";
  rationale: string;
  faithfulness: string;
  answerRelevance: string;
  message: string;
};

const EMPTY_JUDGE_ANNOTATION_DRAFT: JudgeAnnotationDraft = {
  reviewer: "",
  decision: "confirm",
  rationale: "",
  faithfulness: "",
  answerRelevance: "",
  message: "",
};

function JudgeAnnotationPanel({ evaluationId, queryIds }: { evaluationId: string; queryIds: string[] }) {
  const queryClient = useQueryClient();
  const [loadEnabled, setLoadEnabled] = useState(false);
  const [queryId, setQueryId] = useState(queryIds[0] ?? "");
  // Drafts are isolated by evaluation and query. Switching the selector must
  // never move a rationale or score typed for another query into the payload.
  const [drafts, setDrafts] = useState<Record<string, JudgeAnnotationDraft>>({});
  const [pendingKey, setPendingKey] = useState<string | null>(null);
  const draftKey = `${evaluationId}\u0000${queryId}`;
  const draft = drafts[draftKey] ?? EMPTY_JUDGE_ANNOTATION_DRAFT;
  const activeDraftKey = useRef(draftKey);
  activeDraftKey.current = draftKey;
  const updateDraft = (patch: Partial<JudgeAnnotationDraft>) =>
    setDrafts((previous) => ({
      ...previous,
      [draftKey]: { ...(previous[draftKey] ?? EMPTY_JUDGE_ANNOTATION_DRAFT), ...patch },
    }));
  const queryKeyString = queryIds.join("|");
  useEffect(() => {
    if (!queryIds.includes(queryId)) setQueryId(queryIds[0] ?? "");
    setLoadEnabled(false);
  }, [evaluationId, queryId, queryKeyString]);
  const reportQuery = useQuery({
    queryKey: ["judgeOverrideReport", evaluationId],
    queryFn: ({ signal }) => api.judgeOverrideReport(evaluationId, signal),
    enabled: loadEnabled && Boolean(evaluationId),
  });
  const mutation = useMutation({
    mutationFn: (variables: { draftKey: string; queryId: string; payload: {
      query_id: string;
      reviewer: string;
      decision: "confirm" | "override";
      rationale: string;
      faithfulness?: number;
      answer_relevance?: number;
    } }) => api.createJudgeOverride(evaluationId, variables.payload),
    onSuccess: (_data, variables) => {
      setDrafts((previous) => ({
        ...previous,
        [variables.draftKey]: {
          ...(previous[variables.draftKey] ?? EMPTY_JUDGE_ANNOTATION_DRAFT),
          rationale: "",
          faithfulness: "",
          answerRelevance: "",
          message: "Human annotation appended. Original judge estimates remain unchanged.",
        },
      }));
      if (activeDraftKey.current === variables.draftKey) setLoadEnabled(true);
      void queryClient.invalidateQueries({ queryKey: ["judgeOverrideReport", evaluationId] });
    },
    onSettled: (_data, _error, variables) => {
      setPendingKey((current) => (current === variables.draftKey ? null : current));
    },
  });
  const buildPayload = () => {
      const payload: {
        query_id: string;
        reviewer: string;
        decision: "confirm" | "override";
        rationale: string;
        faithfulness?: number;
        answer_relevance?: number;
      } = { query_id: queryId, reviewer: draft.reviewer.trim(), decision: draft.decision, rationale: draft.rationale.trim() };
      if (draft.decision === "override") {
        if (draft.faithfulness.trim() !== "") payload.faithfulness = Number(draft.faithfulness);
        if (draft.answerRelevance.trim() !== "") payload.answer_relevance = Number(draft.answerRelevance);
      }
      return payload;
  };
  const report: JudgeOverrideReport | undefined = reportQuery.data;
  const formatValue = (value: number | null | undefined) => scoreText(value);
  return (
    <details style={{ marginTop: 12 }}>
      <summary className="small">Human adjudication and annotation interface</summary>
      <div style={{ marginTop: 10 }}>
        <InlineNotice intent="info" title="Human annotations are separate append-only records">
          Confirming or overriding never edits the original uncalibrated estimate. Reviewer identity is locally
          asserted, not authenticated. Effective values are annotated estimates, not consensus truth.
        </InlineNotice>
        <Button size="small" appearance="secondary" onClick={() => setLoadEnabled(true)}>
          Load human annotations
        </Button>
        {reportQuery.isLoading ? <LoadingBlock label="Loading human annotations…" /> : null}
        {reportQuery.isError ? (
          <InlineNotice intent="warning" title="Could not load human annotations">
            {formatApiError(reportQuery.error)}
          </InlineNotice>
        ) : null}
        {report ? (
          <div style={{ marginTop: 10 }}>
            <p className="small muted" style={{ marginTop: 0 }}>
              {report.counts.queries_confirmed} queries confirmed · {report.counts.queries_overridden} overridden ·{" "}
              {report.counts.history_records} append-only history records
            </p>
            <div className="table-wrap">
              <table className="data-table">
                <caption className="sr-only">Original, effective and human-annotated judge estimates per query</caption>
                <thead>
                  <tr>
                    <th scope="col">Query</th>
                    <th scope="col">Human decision</th>
                    <th scope="col" className="num">Original faithfulness</th>
                    <th scope="col" className="num">Effective faithfulness</th>
                    <th scope="col" className="num">Original relevance</th>
                    <th scope="col" className="num">Effective relevance</th>
                  </tr>
                </thead>
                <tbody>
                  {report.queries.map((row) => (
                    <tr key={row.query_id}>
                      <th scope="row">{row.query_id}</th>
                      <td>{row.human_decision ? `${row.human_decision} · ${row.human_reviewer ?? "local reviewer"}` : "not annotated"}</td>
                      <td className="num">{formatValue(row.original_metrics.faithfulness)}</td>
                      <td className="num">{formatValue(row.effective_metrics.faithfulness)}</td>
                      <td className="num">{formatValue(row.original_metrics.answer_relevance)}</td>
                      <td className="num">{formatValue(row.effective_metrics.answer_relevance)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {report.history.length > 0 ? (
              <ul className="small muted">
                {report.history.map((item: JudgeOverrideRecord) => (
                  <li key={item.id}>
                    {formatDateTime(item.created_at)} · {item.reviewer} · {item.decision} · {item.query_id} —{" "}
                    {item.rationale}
                  </li>
                ))}
              </ul>
            ) : null}
            <ul className="small muted">
              {report.limitations.map((limitation) => (
                <li key={limitation}>{limitation}</li>
              ))}
            </ul>
          </div>
        ) : null}
        <div className="row" style={{ alignItems: "flex-end", gap: 8, marginTop: 10, flexWrap: "wrap" }}>
          <div className="form-field" style={{ marginBottom: 0 }}>
            <label htmlFor="lab-override-query">Query</label>
            <select
              id="lab-override-query"
              className="native-select"
              value={queryId}
              onChange={(event) => setQueryId(event.target.value)}
            >
              {queryIds.map((id) => (
                <option key={id} value={id}>{id}</option>
              ))}
            </select>
          </div>
          <div className="form-field" style={{ marginBottom: 0 }}>
            <label htmlFor="lab-override-reviewer">Reviewer</label>
            <input
              id="lab-override-reviewer"
              className="native-input"
              value={draft.reviewer}
              maxLength={128}
              onChange={(event) => updateDraft({ reviewer: event.target.value })}
              placeholder="Local reviewer id"
            />
          </div>
          <div className="form-field" style={{ marginBottom: 0 }}>
            <label htmlFor="lab-override-decision">Decision</label>
            <select
              id="lab-override-decision"
              className="native-select"
              value={draft.decision}
              onChange={(event) => updateDraft({ decision: event.target.value as "confirm" | "override" })}
            >
              <option value="confirm">Confirm estimate</option>
              <option value="override">Override estimate</option>
            </select>
          </div>
          {draft.decision === "override" ? (
            <>
              <div className="form-field" style={{ marginBottom: 0 }}>
                <label htmlFor="lab-override-faithfulness">Human faithfulness (0–1)</label>
                <input
                  id="lab-override-faithfulness"
                  className="native-input"
                  inputMode="decimal"
                  value={draft.faithfulness}
                  onChange={(event) => updateDraft({ faithfulness: event.target.value })}
                  placeholder="optional"
                />
              </div>
              <div className="form-field" style={{ marginBottom: 0 }}>
                <label htmlFor="lab-override-relevance">Human relevance (0–1)</label>
                <input
                  id="lab-override-relevance"
                  className="native-input"
                  inputMode="decimal"
                  value={draft.answerRelevance}
                  onChange={(event) => updateDraft({ answerRelevance: event.target.value })}
                  placeholder="optional"
                />
              </div>
            </>
          ) : null}
        </div>
        <div className="form-field" style={{ marginTop: 8 }}>
          <label htmlFor="lab-override-rationale">Rationale (required)</label>
          <textarea
            id="lab-override-rationale"
            className="native-textarea"
            rows={2}
            maxLength={4000}
            value={draft.rationale}
            onChange={(event) => updateDraft({ rationale: event.target.value })}
          />
        </div>
        <div className="row" style={{ alignItems: "center", gap: 8 }}>
          <Button
            appearance="primary"
            disabled={!queryId || !draft.reviewer.trim() || !draft.rationale.trim() || pendingKey !== null}
            onClick={() => {
              const submittedKey = draftKey;
              const submittedQueryId = queryId;
              const payload = buildPayload();
              setPendingKey(submittedKey);
              mutation.mutate({ draftKey: submittedKey, queryId: submittedQueryId, payload });
            }}
          >
            {pendingKey === draftKey ? "Appending annotation…" : "Append human annotation"}
          </Button>
          {mutation.isError && mutation.variables?.draftKey === draftKey ? (
            <span className="small" role="alert">{formatApiError(mutation.error)}</span>
          ) : null}
          {draft.message ? <span className="small muted" role="status">{draft.message}</span> : null}
        </div>
      </div>
    </details>
  );
}

function JudgeMetricTable({ summary }: { summary: JudgeEvaluationSummary }) {
  const metrics = Object.entries(summary.metrics);
  if (metrics.length === 0) {
    return <p className="small muted">This judge evaluation contains no metric summaries.</p>;
  }
  return (
    <div className="table-wrap">
      <table className="data-table">
        <caption className="sr-only">Uncalibrated LLM-judge macro metric estimates with bootstrap intervals</caption>
        <thead>
          <tr>
            <th scope="col">Judge metric (uncalibrated estimate)</th>
            <th scope="col" className="num">Mean</th>
            <th scope="col" className="num">95% bootstrap CI</th>
            <th scope="col" className="num">Valid n</th>
            <th scope="col" className="num">Missing</th>
          </tr>
        </thead>
        <tbody>
          {metrics.map(([key, metric]) => (
            <tr key={key}>
              <th scope="row" title={metric.definition || undefined}>
                {metric.label}
              </th>
              <td className="num">{scoreText(metric.mean)}</td>
              <td className="num">{intervalText(metric)}</td>
              <td className="num">{metric.n}</td>
              <td className="num">{metric.missing}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function StoredJudgeEstimates({
  runId,
  queryTextById,
  focusId = "",
}: {
  runId: string;
  queryTextById: Map<string, string>;
  focusId?: string;
}) {
  const [selectedId, setSelectedId] = useState("");
  const listQuery = useQuery({
    queryKey: ["judgeEvaluations", runId],
    queryFn: ({ signal }) => api.judgeEvaluations(runId, signal),
    enabled: Boolean(runId),
  });
  const evaluations = useMemo(() => listQuery.data?.evaluations ?? [], [listQuery.data]);
  useEffect(() => {
    if (!evaluations.length) {
      if (selectedId) setSelectedId("");
      return;
    }
    if (selectedId && evaluations.some((evaluation) => evaluation.id === selectedId)) return;
    setSelectedId(evaluations[0].id);
  }, [evaluations, selectedId]);
  const appliedFocusId = useRef("");
  useEffect(() => {
    if (!focusId || appliedFocusId.current === focusId) return;
    if (evaluations.some((evaluation) => evaluation.id === focusId)) {
      setSelectedId(focusId);
      appliedFocusId.current = focusId;
    }
  }, [focusId, evaluations]);
  const selectedInCurrentRun = evaluations.some((evaluation) => evaluation.id === selectedId);
  const detailQuery = useQuery({
    queryKey: ["judgeEvaluation", selectedId],
    queryFn: ({ signal }) => api.judgeEvaluation(selectedId, signal),
    enabled: Boolean(selectedId) && selectedInCurrentRun,
  });
  const evaluation: JudgeEvaluationDetail | null = selectedInCurrentRun
    ? (detailQuery.data?.evaluation ?? null)
    : null;
  const result = evaluation?.result ?? null;

  return (
    <section className="panel" aria-labelledby="lab-judge-heading">
      <SectionHeader
        title="Stored LLM-judge estimates (experimental)"
        note="Opt-in CLI/API results · uncalibrated single-judge model estimates · not deterministic scores"
      />
      <span className="sr-only" id="lab-judge-heading">
        Stored LLM-judge estimates (experimental)
      </span>
      <InlineNotice intent="warning" title="Model estimates are not ground truth">
        These records come from the opt-in <code>answers judge</code> CLI or the consent-gated judge form above.
        This stored-estimate panel only reads records and has no API-key field; for remote endpoints the API server
        reads its fixed environment key. Faithfulness covers supplied claims; answer relevance is a rubric ordinal.
        No human calibration, completeness metric, separate semantic groundedness metric, composite score or
        leaderboard is provided.
      </InlineNotice>
      {listQuery.isError && listQuery.data ? (
        <InlineNotice intent="warning" title="Stored judge estimates refresh interrupted">
          Showing the last loaded stored judge estimates; a background refresh failed.{" "}
          <Button size="small" appearance="subtle" onClick={() => void listQuery.refetch()}>
            Retry
          </Button>
        </InlineNotice>
      ) : null}
      {listQuery.isLoading ? (
        <LoadingBlock label="Loading stored judge estimates…" />
      ) : listQuery.isError && !listQuery.data ? (
        <ErrorBlock
          title="Could not load stored judge estimates"
          message={formatApiError(listQuery.error)}
          onRetry={() => void listQuery.refetch()}
        />
      ) : evaluations.length === 0 ? (
        <p className="small muted" style={{ marginBottom: 0 }}>
          No judge estimates are stored for this run. Load an answer artifact above and use the consent-gated judge
          form, or the CLI <code>answers judge</code> command with explicit <code>--allow-content-upload</code>{" "}
          consent, to create one. This stored-estimate panel only reads existing records.
        </p>
      ) : (
        <>
          <div className="form-field" style={{ maxWidth: 620 }}>
            <label htmlFor="lab-judge-evaluation">Stored judge evaluation</label>
            <select
              id="lab-judge-evaluation"
              className="native-select"
              value={selectedId}
              onChange={(event) => setSelectedId(event.target.value)}
            >
              {evaluations.map((item: JudgeEvaluationListItem) => (
                <option key={item.id} value={item.id}>
                  {formatDateTime(item.created_at)} · {item.judge_model} · {item.summary.answers_evaluated} answers
                </option>
              ))}
            </select>
          </div>
          {detailQuery.isError && detailQuery.data ? (
            <InlineNotice intent="warning" title="Stored judge evaluation refresh interrupted">
              Showing the last loaded stored judge evaluation; a background refresh failed.{" "}
              <Button size="small" appearance="subtle" onClick={() => void detailQuery.refetch()}>
                Retry
              </Button>
            </InlineNotice>
          ) : null}
          {detailQuery.isLoading ? (
            <LoadingBlock label="Loading the stored judge evaluation…" />
          ) : detailQuery.isError && !detailQuery.data ? (
            <ErrorBlock
              title="Could not load this judge evaluation"
              message={formatApiError(detailQuery.error)}
              onRetry={() => void detailQuery.refetch()}
            />
          ) : result && evaluation ? (
            <div style={{ marginTop: 14 }}>
              <div className="row" style={{ marginBottom: 6 }}>
                <ToneBadge tone="warning">Uncalibrated · single judge</ToneBadge>
                <ToneBadge tone="brand">LLM judge</ToneBadge>
                <span className="small muted">
                  {result.judge.model} · {result.judge.repeats} repeats · prompt {result.evaluator.prompt_version}
                </span>
              </div>
              <p className="small muted" style={{ marginTop: 0 }}>
                Evaluation <code>{result.evaluation_id}</code> · {formatDateTime(result.evaluated_at)} · provider{" "}
                {result.provider.name} · {result.coverage.evaluated_queries}/{result.coverage.expected_queries} queries ·{" "}
                {result.summary.answers_with_valid_judgments} answers with valid judgments · repeats{" "}
                {result.summary.repeats_valid}/{result.summary.repeats_planned} valid ({result.summary.repeats_failed}{" "}
                failed) · {result.evaluator.calibration.note}
              </p>
              <JudgeMetricTable summary={result.summary} />
              <p className="small muted" style={{ marginTop: 8 }}>
                Raw modal agreement: claim verdict{" "}
                {scoreText(result.summary.agreement.claim_verdict_agreement_mean)}, answer-relevance ordinal{" "}
                {scoreText(result.summary.agreement.answer_relevance_ordinal_agreement_mean)} across{" "}
                {result.summary.agreement.n_answers} answers. Chance-corrected claim-verdict Fleiss κ mean:{" "}
                {scoreText(result.summary.agreement.claim_verdict_fleiss_kappa_mean ?? null)} across{" "}
                {result.summary.agreement.claim_verdict_fleiss_kappa_n ?? 0} answers with defined κ (requires two
                claims and two valid repeats, and variation). {result.summary.agreement.note}
              </p>
              <details style={{ marginTop: 10 }}>
                <summary className="small">Per-query judge estimates ({result.results.length})</summary>
                <div className="table-wrap">
                  <table className="data-table">
                    <caption className="sr-only">Per-query uncalibrated LLM-judge estimates</caption>
                    <thead>
                      <tr>
                        <th scope="col">Query</th>
                        <th scope="col">Status</th>
                        <th scope="col" className="num">Faithfulness</th>
                        <th scope="col" className="num">Relevance</th>
                        <th scope="col" className="num">Valid / failed repeats</th>
                        <th scope="col" className="num">Claim agreement</th>
                        <th scope="col" className="num">Fleiss κ</th>
                        <th scope="col" className="num">Relevance agreement</th>
                      </tr>
                    </thead>
                    <tbody>
                      {result.results.map((row) => (
                        <tr key={row.query_id}>
                          <th scope="row">
                            {queryTextById.get(row.query_id) ?? row.query_id}
                            <span className="query-id">{row.query_id}</span>
                          </th>
                          <td>{row.status}</td>
                          <td className="num">{scoreText(row.metrics.faithfulness)}</td>
                          <td className="num">{scoreText(row.metrics.answer_relevance)}</td>
                          <td className="num">
                            {row.repeats_valid} / {row.repeats_failed}
                          </td>
                          <td className="num">{scoreText(row.agreement.claim_verdict_agreement)}</td>
                          <td className="num">{scoreText(row.agreement.claim_verdict_fleiss_kappa ?? null)}</td>
                          <td className="num">{scoreText(row.agreement.answer_relevance_ordinal_agreement)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </details>
              <details style={{ marginTop: 10 }}>
                <summary className="small">Record limitations</summary>
                <ul className="small muted">
                  {result.limitations.map((limitation) => (
                    <li key={limitation}>{limitation}</li>
                  ))}
                </ul>
              </details>
              <JudgeAnnotationPanel evaluationId={evaluation.id} queryIds={result.results.map((row) => row.query_id)} />
            </div>
          ) : null}
        </>
      )}
    </section>
  );
}

function answerInputIsUsable(document: Record<string, unknown>): boolean {
  return Array.isArray(document.answers);
}
