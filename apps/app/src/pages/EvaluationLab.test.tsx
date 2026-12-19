import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import type {
  AnswerEvaluationDetail,
  AnswerEvaluationListItem,
  AnswerEvaluationResult,
  AnswerMetricDefinition,
  AnswerMetricSummary,
  ExtractiveAnswerGenerationResult,
  JudgeEvaluationDetail,
  JudgeEvaluationListItem,
  JudgeEvaluationSummary,
  LLMAnswerGenerationResult,
} from "../api/types";
import { makeRunDetail, makeRunListItem } from "../test/fixtures";
import { EvaluationLabPage, StoredJudgeEstimates } from "./EvaluationLab";

vi.mock("../api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api/client")>();
  return {
    ...actual,
    api: {
      ...actual.api,
      runs: vi.fn(),
      run: vi.fn(),
      answerEvaluations: vi.fn(),
      answerEvaluation: vi.fn(),
      evaluateAnswers: vi.fn(),
      generateExtractiveAnswers: vi.fn(),
      generateLlmAnswers: vi.fn(),
      judgeEvaluations: vi.fn(),
      judgeEvaluation: vi.fn(),
      createJudgeEvaluation: vi.fn(),
      judgeOverrideReport: vi.fn(),
      createJudgeOverride: vi.fn(),
    },
  };
});

const METRIC_LABELS: Record<string, string> = {
  citation_in_context_rate: "Citation in-context rate",
  citation_relevant_rate: "Citation judged-relevant rate",
  claim_citation_coverage: "Claim citation coverage",
  claim_relevant_citation_rate: "Claims with judged-relevant citation",
  citation_quote_match_rate: "Citation quote match rate",
  reference_token_f1: "Reference token F1",
  reference_exact_match: "Reference exact match",
};

function makeMetrics(value = 1): Record<string, AnswerMetricSummary> {
  return Object.fromEntries(
    Object.entries(METRIC_LABELS).map(([key, label]) => [
      key,
      {
        label,
        definition: `${label} definition supplied by the evaluator.`,
        higher_is_better: true,
        range: "0-1",
        mean: value,
        ci_low: value === 1 ? 0.9 : 0.5,
        ci_high: 1,
        n: 27,
        missing: 0,
      },
    ]),
  );
}

function makeDefinitions(): Record<string, AnswerMetricDefinition> {
  return Object.fromEntries(
    Object.entries(makeMetrics()).map(([key, metric]) => [
      key,
      {
        label: metric.label,
        definition: metric.definition,
        higher_is_better: metric.higher_is_better,
        range: metric.range,
      },
    ]),
  );
}

function makeAnswerDetail(options: { partial?: boolean } = {}): AnswerEvaluationDetail {
  const partial = options.partial ?? false;
  const coverage = partial
    ? {
        expected_queries: 27,
        evaluated_queries: 1,
        missing_answer_ids: ["q2"],
        missing_retrieval_ids: [],
        partial: true,
      }
    : {
        expected_queries: 27,
        evaluated_queries: 27,
        missing_answer_ids: [],
        missing_retrieval_ids: [],
        partial: false,
      };
  const metrics = makeMetrics(partial ? 0.75 : 1);
  const result: AnswerEvaluationResult = {
    schema_version: "1.0",
    kind: "grounded_answer_evaluation",
    evaluation_id: "answer_20261219T100000_abcdef",
    evaluated_at: "2026-12-19T10:00:00+00:00",
    evaluator: {
      id: "deterministic-citation-reference-v1",
      name: "Deterministic citation and reference-overlap evaluator",
      version: "1.0",
      kind: "deterministic",
      metric_definitions: makeDefinitions(),
    },
    run: {
      id: "run_1",
      name: "UI benchmark",
      status: "completed",
      dataset_id: "synthetic-enterprise",
      dataset_version: "1.0.0",
      dataset_sha256: "dataset-hash",
      k: 5,
      relevance_threshold: 1,
      seed: 20260717,
      bootstrap_samples: 100,
    },
    provider: { id: "local-bm25", provider: "local-bm25", name: "BM25 baseline" },
    answer_artifact: {
      schema_version: "1.0",
      producer: { kind: "vitest-answer-artifact" },
      answers_supplied: partial ? 1 : 27,
      answers_sha256: "abcdef0123456789abcdef0123456789",
    },
    coverage,
    results: [
      {
        query_id: "q1",
        status: "answered",
        answer_sha256: "answer-hash",
        metrics: Object.fromEntries(Object.keys(METRIC_LABELS).map((key) => [key, 1])),
        diagnostics: {
          retrieved_hits_considered: 5,
          claims_total: 1,
          claims_with_any_citation: 1,
          claims_with_valid_citation: 1,
          claims_with_relevant_citation: 1,
          citation_occurrences: 1,
          citations_in_context: 1,
          citations_out_of_range: 0,
          citations_unmapped: 0,
          citations_unjudged: 0,
          citations_below_threshold: 0,
          citations_relevant: 1,
          citations_with_quote: 1,
          citation_quotes_matched: 1,
          answer_token_count: 5,
          reference_token_count: 5,
        },
        claims: [
          {
            claim_id: "claim-1",
            citations: [
              {
                hit_rank: 1,
                in_context: true,
                document_id: "doc-1",
                judged_grade: 2,
                judged_relevant: true,
                quote_supplied: true,
                quote_matched: true,
              },
            ],
            has_valid_citation: true,
            has_relevant_citation: true,
          },
        ],
        cited_ranks: [1],
      },
    ],
    summary: {
      answers_evaluated: partial ? 1 : 27,
      status_counts: { answered: partial ? 1 : 27, abstained: 0 },
      metrics,
    },
    limitations: [
      "No answer generation or LLM judge. Deterministic structural and lexical signals only.",
      "Not semantic groundedness, faithfulness, answer relevance or claim entailment.",
    ],
  };
  return {
    id: result.evaluation_id,
    run_id: "run_1",
    provider_id: "local-bm25",
    evaluator_id: result.evaluator.id,
    evaluator_version: result.evaluator.version,
    answers_sha256: result.answer_artifact.answers_sha256,
    created_at: result.evaluated_at,
    result,
  };
}

function toListItem(detail: AnswerEvaluationDetail): AnswerEvaluationListItem {
  const result = detail.result;
  return {
    id: detail.id,
    run_id: detail.run_id,
    provider_id: detail.provider_id,
    evaluator_id: detail.evaluator_id,
    evaluator_version: detail.evaluator_version,
    answers_sha256: detail.answers_sha256,
    created_at: detail.created_at,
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

function makeAnswerDocument(count = 27): Record<string, unknown> {
  return {
    schema_version: "1.0",
    producer: { kind: "vitest-answer-artifact" },
    answers: Array.from({ length: count }, (_, index) => ({
      query_id: `q${index + 1}`,
      status: "answered",
      answer_text: "Synthetic answer fixture used only by the Evaluation Lab component test.",
      claims: [],
    })),
  };
}

function makeExtractiveGeneration(): ExtractiveAnswerGenerationResult {
  const baseAnswers = (makeAnswerDocument(27).answers ?? []) as Array<Record<string, unknown>>;
  const answers = baseAnswers.map((answer, index) => {
    if (index === 0) {
      const text = "Remote work is allowed three days per week.";
      return {
        ...answer,
        answer_text: text,
        claims: [
          {
            id: "claim-1",
            text,
            citations: [{ hit_rank: 1, quote: text }],
          },
        ],
      };
    }
    if (index >= 1 && index <= 3) {
      return { ...answer, status: "abstained", answer_text: "", claims: [] };
    }
    return answer;
  });
  const document = {
    ...makeAnswerDocument(27),
    answers,
    producer: {
      kind: "deterministic-extractive-answer-baseline",
      generator: { id: "deterministic-extractive-answer-v1" },
    },
  };
  return {
    ok: true,
    schema_version: "1.0",
    kind: "extractive_answer_generation",
    generator: {
      id: "deterministic-extractive-answer-v1",
      name: "Deterministic lexical sentence-extraction answer baseline",
      version: "1.0",
      kind: "extractive_answer_baseline",
      parameters: { max_claims: 2, max_quote_chars: 400 },
    },
    run: { id: "run_1", k: 5 },
    provider: { id: "local-bm25", provider: "local-bm25", name: "BM25 baseline" },
    document,
    coverage: {
      expected_queries: 27,
      generated_answers: 27,
      missing_retrieval_ids: [],
      partial: false,
    },
    summary: {
      answers_generated: 27,
      answered: 24,
      abstained: 3,
      claims_generated: 45,
      queries_without_lexical_match: ["q27"],
    },
    details: [],
    limitations: ["Lexical extraction only; not LLM synthesis or a quality claim."],
  };
}

function makeLlmGeneration(): LLMAnswerGenerationResult {
  const extractive = makeExtractiveGeneration();
  const answers = (extractive.document.answers ?? []) as Array<Record<string, unknown>>;
  const document = {
    ...extractive.document,
    answers: answers.map((answer, index) => {
      if (index !== 0) return answer;
      return {
        ...answer,
        answer_text: "LLM-generated fixture answer for the first selected query.",
        claims: [
          {
            id: "claim-1",
            text: "An LLM-generated claim with two cited evidence items.",
            citations: [
              { hit_rank: 1, quote: "First simulated quote." },
              { hit_rank: 2, quote: "Second simulated quote." },
            ],
          },
        ],
      };
    }),
    producer: {
      kind: "llm_answer_generation",
      generator: { id: "openai-compatible-llm-answer-generator-v1" },
    },
  };
  return {
    ok: true,
    api_key_used: false,
    schema_version: "1.0",
    kind: "llm_answer_generation",
    generator: {
      id: "openai-compatible-llm-answer-generator-v1",
      version: "1.0",
      prompt_version: "llm-answer-v1",
      prompt_sha256: "prompt-sha",
    },
    generator_config: { endpoint: "http://127.0.0.1:11434/v1/chat/completions", model: "fixture-llm" },
    run: { id: "run_1", name: "UI benchmark" },
    provider: { id: "local-bm25", provider: "local-bm25", name: "BM25 baseline" },
    consent: { content_upload_confirmed: true, note: "Fixture consent for component test only." },
    coverage: {
      expected_queries: 27,
      generated_answers: 27,
      missing_retrieval_ids: [],
      partial: false,
    },
    document,
    details: answers.map((answer, index) => {
      const status = answer.status === "abstained" ? "abstained" : "answered";
      return {
        query_id: typeof answer.query_id === "string" ? answer.query_id : `q${index + 1}`,
        status,
        request_sha256: "a".repeat(64),
        response_id: `resp-${index + 1}`,
        usage: { total_tokens: 28 },
        raw_content: "{}",
        evidence: [{ hit_rank: 1 }],
        claims_generated: Array.isArray(answer.claims) ? answer.claims.length : 0,
        answered: status === "answered",
      };
    }),
    limitations: ["Fake-transport component fixture only; not live model evidence."],
  };
}

function renderLab(queryClient?: QueryClient) {
  const client = queryClient ?? new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={["/lab"]}>
        <Routes>
          <Route path="/lab" element={<EvaluationLabPage />} />
          <Route path="/benchmarks" element={<h1>Benchmark builder route</h1>} />
          <Route path="/reports" element={<h1>Reports route</h1>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const JUDGE_SUMMARY: JudgeEvaluationSummary = {
  answers_evaluated: 2,
  answers_with_valid_judgments: 1,
  answers_with_no_valid_judgments: 1,
  repeats_planned: 4,
  repeats_valid: 3,
  repeats_failed: 1,
  status_counts: { answered: 1, abstained: 1 },
  metrics: {
    faithfulness: {
      label: "Faithfulness (claim support)",
      definition: "Fraction of supplied claims judged supported; a model estimate, not ground truth.",
      higher_is_better: true,
      range: "0–1",
      mean: 0.75,
      ci_low: 0.5,
      ci_high: 1,
      n: 1,
      missing: 1,
    },
    answer_relevance: {
      label: "Answer relevance",
      definition: "Rubric ordinal mapped to 0–1; a model estimate, not correctness.",
      higher_is_better: true,
      range: "0–1",
      mean: 0.5,
      ci_low: 0.25,
      ci_high: 0.75,
      n: 2,
      missing: 0,
    },
  },
  agreement: {
    n_answers: 1,
    claim_verdict_agreement_mean: 0.5,
    answer_relevance_ordinal_agreement_mean: 1,
    claim_verdict_fleiss_kappa_mean: 0.25,
    claim_verdict_fleiss_kappa_n: 1,
    note: "Raw modal agreement is not chance-corrected or human calibration.",
  },
};

function makeJudgeDetail(): JudgeEvaluationDetail {
  return {
    id: "judge_20261219T100000_abcdef",
    run_id: "run_1",
    provider_id: "local-bm25",
    evaluator_id: "openai-compatible-llm-judge-v1",
    evaluator_version: "1.0",
    prompt_version: "judge-rubric-v1",
    judge_model: "fixture-judge-1",
    answers_sha256: "judge-answers-sha",
    created_at: "2026-12-19T10:00:00+00:00",
    result: {
      schema_version: "1.0",
      kind: "llm_judge_evaluation",
      evaluation_id: "judge_20261219T100000_abcdef",
      evaluated_at: "2026-12-19T10:00:00+00:00",
      evaluator: {
        id: "openai-compatible-llm-judge-v1",
        name: "OpenAI-compatible claim-faithfulness and answer-relevance judge",
        version: "1.0",
        kind: "llm_judge",
        prompt_version: "judge-rubric-v1",
        calibration: {
          status: "uncalibrated",
          human_calibration_performed: false,
          single_judge: true,
          note: "LLM judgments are estimates, not ground truth.",
        },
      },
      judge: { model: "fixture-judge-1", repeats: 2, temperature: 0, endpoint: "https://judge.example/v1/chat/completions" },
      consent: { content_upload_confirmed: true },
      run: { id: "run_1" },
      provider: { id: "local-bm25", provider: "local-bm25", name: "BM25 baseline" },
      answer_artifact: {
        schema_version: "1.0",
        producer: { kind: "vitest-judge-artifact" },
        answers_supplied: 2,
        answers_sha256: "judge-answers-sha",
      },
      coverage: {
        expected_queries: 2,
        evaluated_queries: 2,
        missing_answer_ids: [],
        missing_retrieval_ids: [],
        partial: false,
      },
      started_at: "2026-12-19T10:00:00+00:00",
      finished_at: "2026-12-19T10:00:01+00:00",
      results: [
        {
          query_id: "q-1",
          status: "answered",
          answer_sha256: "answer-a",
          claims_supplied: 2,
          metrics: { faithfulness: 0.75, answer_relevance: 1 },
          repeats_valid: 2,
          repeats_failed: 0,
          agreement: {
            repeats_compared: 2,
            claim_verdict_agreement: 0.5,
            claim_verdict_fleiss_kappa: 0.25,
            answer_relevance_ordinal_agreement: 1,
          },
        },
        {
          query_id: "q-2",
          status: "abstained",
          answer_sha256: "answer-b",
          claims_supplied: 0,
          metrics: { faithfulness: null, answer_relevance: null },
          repeats_valid: 1,
          repeats_failed: 1,
          agreement: {
            repeats_compared: 1,
            claim_verdict_agreement: null,
            answer_relevance_ordinal_agreement: null,
          },
        },
      ],
      summary: JUDGE_SUMMARY,
      limitations: ["LLM judgments are estimates, not ground truth."],
    },
  };
}

function judgeListItem(detail: JudgeEvaluationDetail): JudgeEvaluationListItem {
  return {
    ...detail,
    evaluation_id: detail.result.evaluation_id,
    evaluated_at: detail.result.evaluated_at,
    summary: detail.result.summary,
    coverage: detail.result.coverage,
    provider: detail.result.provider,
    answer_artifact: detail.result.answer_artifact,
    evaluator: {
      id: detail.evaluator_id,
      name: detail.result.evaluator.name,
      version: detail.evaluator_version,
      kind: detail.result.evaluator.kind,
      prompt_version: detail.prompt_version,
    },
  };
}

describe("EvaluationLabPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(api.judgeEvaluations).mockImplementation(async (runId) => ({
      ok: true,
      run_id: runId,
      evaluations: [],
    }));
  });

  it("shows the deterministic boundary and a useful empty state before any retrieval run exists", async () => {
    vi.mocked(api.runs).mockResolvedValue({ ok: true, runs: [] });
    renderLab();
    expect(screen.getByRole("heading", { level: 1, name: "Evaluation Lab" })).toBeInTheDocument();
    expect(
      screen.getByText("Deterministic checks and stored judge estimates are separate"),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Optional judge records shown below come from the opt-in CLI or the consent-gated judge form/),
    ).toBeInTheDocument();
    await screen.findByText("No run with completed retrieval evidence yet");
    expect(api.run).not.toHaveBeenCalled();
    await userEvent.setup().click(screen.getByRole("button", { name: /Open benchmark builder/ }));
    expect(screen.getByRole("heading", { name: "Benchmark builder route" })).toBeInTheDocument();
  });

  it("keeps the last loaded Evaluation Lab runs and warns when their background refresh fails", async () => {
    vi.mocked(api.runs)
      .mockResolvedValueOnce({ ok: true, runs: [makeRunListItem()] })
      .mockRejectedValueOnce(new Error("evaluation lab runs refresh failed"));
    vi.mocked(api.run).mockResolvedValue(makeRunDetail());
    vi.mocked(api.answerEvaluations).mockResolvedValue({ ok: true, run_id: "run_1", evaluations: [] });
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    renderLab(queryClient);
    expect(await screen.findByLabelText("Run with retrieval evidence")).toBeInTheDocument();
    await act(async () => {
      await queryClient.invalidateQueries({ queryKey: ["runs"] });
    });
    await waitFor(() => expect(api.runs).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("Evaluation Lab runs refresh interrupted")).toBeInTheDocument();
    expect(screen.getByLabelText("Run with retrieval evidence")).toBeInTheDocument();
  });

  it("keeps the loaded stored-evaluations state and warns when its background refresh fails", async () => {
    vi.mocked(api.runs).mockResolvedValue({ ok: true, runs: [makeRunListItem()] });
    vi.mocked(api.run).mockResolvedValue(makeRunDetail());
    vi.mocked(api.answerEvaluations)
      .mockResolvedValueOnce({ ok: true, run_id: "run_1", evaluations: [] })
      .mockRejectedValueOnce(new Error("stored evaluations refresh failed"));
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    renderLab(queryClient);
    await waitFor(() => expect(api.answerEvaluations).toHaveBeenCalledTimes(1));
    expect(await screen.findByText(/No evaluations are stored for this run yet/)).toBeInTheDocument();
    await act(async () => {
      await queryClient.invalidateQueries({ queryKey: ["answerEvaluations", "run_1"] });
    });
    await waitFor(() => expect(api.answerEvaluations).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("Stored evaluations refresh interrupted")).toBeInTheDocument();
    expect(screen.getByText(/No evaluations are stored for this run yet/)).toBeInTheDocument();
  });

  it("imports an answer artifact and displays the stored deterministic evaluation", async () => {
    const detail = makeAnswerDetail();
    let created = false;
    vi.mocked(api.runs).mockResolvedValue({ ok: true, runs: [makeRunListItem()] });
    vi.mocked(api.run).mockResolvedValue(makeRunDetail());
    vi.mocked(api.answerEvaluations).mockImplementation(async () => ({
      ok: true,
      run_id: "run_1",
      evaluations: created ? [toListItem(detail)] : [],
    }));
    vi.mocked(api.answerEvaluation).mockResolvedValue({ ok: true, evaluation: detail });
    vi.mocked(api.evaluateAnswers).mockImplementation(async () => {
      created = true;
      return { ok: true, evaluation: detail };
    });
    renderLab();
    const user = userEvent.setup();
    const fileInput = await screen.findByLabelText("Answer-artifact JSON");
    const document = makeAnswerDocument();
    await user.upload(
      fileInput,
      new File([JSON.stringify(document)], "answers.json", { type: "application/json" }),
    );
    await screen.findByText("answers.json");
    expect(screen.getByText(/27 answer artifacts/)).toBeInTheDocument();
    const submit = screen.getByRole("button", { name: "Evaluate answers" });
    expect(submit).toBeEnabled();
    await user.click(submit);
    await waitFor(() =>
      expect(api.evaluateAnswers).toHaveBeenCalledWith("run_1", {
        provider_id: "local-bm25",
        answers: document,
        allow_partial: false,
      }),
    );
    await screen.findByRole("heading", { name: "Stored answer evaluation" });
    expect(screen.getByText("Citation in-context rate")).toBeInTheDocument();
    expect(screen.getByText(/27 answers · full coverage · reference F1 1\.000/)).toBeInTheDocument();
    expect(screen.getByText(/None of these is claim entailment/)).toBeInTheDocument();
    expect(screen.getAllByText("BM25 baseline").length).toBeGreaterThan(0);
    const querySummary = screen.getByText("What approvals are required for a purchase above 10,000 USD?");
    await user.click(querySummary);
    await screen.findByText(/rank 1 · in context · grade 2 \(relevant\) · doc-1 · quote matched/);
    expect(screen.getByRole("button", { name: "Download evaluation JSON" })).toBeEnabled();
  });

  it("submits with the first valid provider when run detail is already cached at mount", async () => {
    const detail = makeAnswerDetail();
    const runDetail = makeRunDetail();
    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false, staleTime: 60_000 } },
    });
    queryClient.setQueryData(["runs"], { ok: true, runs: [makeRunListItem()] });
    queryClient.setQueryData(["run", "run_1"], runDetail);
    queryClient.setQueryData(["answerEvaluations", "run_1"], {
      ok: true,
      run_id: "run_1",
      evaluations: [],
    });
    vi.mocked(api.runs).mockResolvedValue({ ok: true, runs: [makeRunListItem()] });
    vi.mocked(api.run).mockResolvedValue(runDetail);
    vi.mocked(api.answerEvaluations).mockResolvedValue({ ok: true, run_id: "run_1", evaluations: [] });
    vi.mocked(api.evaluateAnswers).mockResolvedValue({ ok: true, evaluation: detail });
    renderLab(queryClient);
    const user = userEvent.setup();
    const fileInput = await screen.findByLabelText("Answer-artifact JSON");
    await user.upload(
      fileInput,
      new File([JSON.stringify(makeAnswerDocument())], "cached.json", { type: "application/json" }),
    );
    await screen.findByText("cached.json");
    const submit = screen.getByRole("button", { name: "Evaluate answers" });
    expect(submit).toBeEnabled();
    await user.click(submit);
    await waitFor(() =>
      expect(api.evaluateAnswers).toHaveBeenCalledWith(
        "run_1",
        expect.objectContaining({ provider_id: "local-bm25" }),
      ),
    );
  });

  it("ignores a stale answer-file read when a newer file is selected", async () => {
    vi.mocked(api.runs).mockResolvedValue({ ok: true, runs: [makeRunListItem()] });
    vi.mocked(api.run).mockResolvedValue(makeRunDetail());
    vi.mocked(api.answerEvaluations).mockResolvedValue({ ok: true, run_id: "run_1", evaluations: [] });
    renderLab();
    const fileInput = await screen.findByLabelText("Answer-artifact JSON");
    let resolveSlow: (text: string) => void = () => undefined;
    const slow = new File(["{}"], "slow-answers.json", { type: "application/json" });
    Object.defineProperty(slow, "text", {
      configurable: true,
      value: () =>
        new Promise<string>((resolve) => {
          resolveSlow = resolve;
        }),
    });
    const faster = new File([JSON.stringify(makeAnswerDocument())], "fresh-answers.json", {
      type: "application/json",
    });
    Object.defineProperty(fileInput, "files", { configurable: true, value: [slow] });
    fireEvent.change(fileInput);
    await waitFor(() => expect(resolveSlow).toBeDefined());
    Object.defineProperty(fileInput, "files", { configurable: true, value: [faster] });
    fireEvent.change(fileInput);
    await screen.findByText(/fresh-answers\.json/);
    await act(async () => {
      resolveSlow(JSON.stringify(makeAnswerDocument()));
      await Promise.resolve();
    });
    expect(screen.queryByText(/slow-answers\.json/)).not.toBeInTheDocument();
    expect(screen.getAllByText(/fresh-answers\.json/).length).toBeGreaterThan(0);
    expect(screen.queryByText("Check the answer-artifact file")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Evaluate answers" })).toBeEnabled();
  });

  it("reopens a stored partial evaluation and exposes its coverage details", async () => {
    const detail = makeAnswerDetail({ partial: true });
    vi.mocked(api.runs).mockResolvedValue({ ok: true, runs: [makeRunListItem()] });
    vi.mocked(api.run).mockResolvedValue(makeRunDetail());
    vi.mocked(api.answerEvaluations).mockResolvedValue({
      ok: true,
      run_id: "run_1",
      evaluations: [toListItem(detail)],
    });
    vi.mocked(api.answerEvaluation).mockResolvedValue({ ok: true, evaluation: detail });
    renderLab();
    await screen.findByRole("heading", { name: "Stored answer evaluation" });
    expect(api.answerEvaluation).toHaveBeenCalledWith("answer_20261219T100000_abcdef", expect.anything());
    expect(screen.getByText("Partial coverage")).toBeInTheDocument();
    expect(screen.getByText("1 of 27 selected queries evaluated")).toBeInTheDocument();
    expect(screen.getByText(/Partial coverage details \(1 missing answers, 0 missing retrieval contexts\)/)).toBeInTheDocument();
    expect(screen.getByText("1 answers · partial coverage · reference F1 0.750")).toBeInTheDocument();
  });

  it("keeps the stored answer evaluation and warns when its background refresh fails", async () => {
    const detail = makeAnswerDetail({ partial: true });
    vi.mocked(api.runs).mockResolvedValue({ ok: true, runs: [makeRunListItem()] });
    vi.mocked(api.run).mockResolvedValue(makeRunDetail());
    vi.mocked(api.answerEvaluations).mockResolvedValue({
      ok: true,
      run_id: "run_1",
      evaluations: [toListItem(detail)],
    });
    vi.mocked(api.answerEvaluation)
      .mockResolvedValueOnce({ ok: true, evaluation: detail })
      .mockRejectedValueOnce(new Error("answer evaluation refresh failed"));
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    renderLab(queryClient);
    expect(await screen.findByRole("heading", { name: "Stored answer evaluation" })).toBeInTheDocument();
    await waitFor(() => expect(api.answerEvaluation).toHaveBeenCalledTimes(1));
    await act(async () => {
      await queryClient.invalidateQueries({
        queryKey: ["answerEvaluation", "answer_20261219T100000_abcdef"],
      });
    });
    await waitFor(() => expect(api.answerEvaluation).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("Stored answer evaluation refresh interrupted")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Stored answer evaluation" })).toBeInTheDocument();
    expect(screen.getByText("Partial coverage")).toBeInTheDocument();
  });

  it("rejects a non-object JSON file before enabling any evaluation request", async () => {
    vi.mocked(api.runs).mockResolvedValue({ ok: true, runs: [makeRunListItem()] });
    vi.mocked(api.run).mockResolvedValue(makeRunDetail());
    vi.mocked(api.answerEvaluations).mockResolvedValue({ ok: true, run_id: "run_1", evaluations: [] });
    renderLab();
    const user = userEvent.setup();
    const fileInput = await screen.findByLabelText("Answer-artifact JSON");
    await user.upload(
      fileInput,
      new File(["[]"], "not-an-artifact.json", { type: "application/json" }),
    );
    await screen.findByText("Check the answer-artifact file");
    expect(screen.getByText("The file must contain a JSON object with an answers array.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Evaluate answers" })).toBeDisabled();
    expect(api.evaluateAnswers).not.toHaveBeenCalled();
  });

  it("generates extractive baseline answers via the API, loads the artifact, and evaluates it", async () => {
    const detail = makeAnswerDetail();
    const generation = makeExtractiveGeneration();
    vi.mocked(api.runs).mockResolvedValue({ ok: true, runs: [makeRunListItem()] });
    vi.mocked(api.run).mockResolvedValue(makeRunDetail());
    vi.mocked(api.answerEvaluations).mockResolvedValue({ ok: true, run_id: "run_1", evaluations: [] });
    vi.mocked(api.generateExtractiveAnswers).mockResolvedValue(generation);
    vi.mocked(api.evaluateAnswers).mockResolvedValue({ ok: true, evaluation: detail });
    renderLab();
    const user = userEvent.setup();
    const maxClaims = await screen.findByLabelText("Max extracted claims");
    await user.clear(maxClaims);
    await user.type(maxClaims, "3");
    const maxQuoteChars = screen.getByLabelText("Max quote characters");
    await user.clear(maxQuoteChars);
    await user.type(maxQuoteChars, "250");
    const generate = screen.getByRole("button", { name: "Generate extractive answers" });
    await waitFor(() => expect(generate).toBeEnabled());
    await user.click(generate);
    await waitFor(() =>
      expect(api.generateExtractiveAnswers).toHaveBeenCalledWith("run_1", {
        provider_id: "local-bm25",
        max_claims: 3,
        max_quote_chars: 250,
        allow_partial: false,
      }),
    );
    await screen.findByText("Extractive baseline answers loaded");
    expect(
      screen.getByText(/Generated 27 answers: 24 answered, 3 abstained, 45 copied sentence claims/),
    ).toBeInTheDocument();
    expect(screen.getByText("generated extractive baseline answers")).toBeInTheDocument();
    expect(screen.getByText(/27 answer artifacts/)).toBeInTheDocument();
    expect(screen.getByText("Review generated answers (27)")).toBeInTheDocument();
    expect(screen.getByText(/Remote work is allowed three days per week\./)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Download generated answers JSON" })).toBeEnabled();
    const submit = screen.getByRole("button", { name: "Evaluate answers" });
    await waitFor(() => expect(submit).toBeEnabled());
    await user.click(submit);
    await waitFor(() =>
      expect(api.evaluateAnswers).toHaveBeenCalledWith("run_1", {
        provider_id: "local-bm25",
        answers: generation.document,
        allow_partial: false,
      }),
    );
  });

  it("clears generated extractive answers when the provider changes", async () => {
    const generation = makeExtractiveGeneration();
    const runDetail = makeRunDetail({
      providers: [
        { provider_id: "local-bm25", name: "BM25 baseline" },
        { provider_id: "local-hybrid", name: "Hybrid RRF baseline" },
      ],
    });
    vi.mocked(api.runs).mockResolvedValue({ ok: true, runs: [makeRunListItem()] });
    vi.mocked(api.run).mockResolvedValue(runDetail);
    vi.mocked(api.answerEvaluations).mockResolvedValue({ ok: true, run_id: "run_1", evaluations: [] });
    vi.mocked(api.generateExtractiveAnswers).mockResolvedValue(generation);
    renderLab();
    const user = userEvent.setup();
    const generate = await screen.findByRole("button", { name: "Generate extractive answers" });
    await waitFor(() => expect(generate).toBeEnabled());
    await user.click(generate);
    await screen.findByText("Extractive baseline answers loaded");
    expect(screen.getByRole("button", { name: "Evaluate answers" })).toBeEnabled();
    await user.selectOptions(screen.getByLabelText("Provider"), "local-hybrid");
    await waitFor(() =>
      expect(screen.queryByText("Extractive baseline answers loaded")).not.toBeInTheDocument(),
    );
    expect(screen.getByRole("button", { name: "Evaluate answers" })).toBeDisabled();
  });

  it("requires consent, sends LLM endpoint/model settings, loads generated answers and evaluates them", async () => {
    const detail = makeAnswerDetail();
    const generation = makeLlmGeneration();
    vi.mocked(api.runs).mockResolvedValue({ ok: true, runs: [makeRunListItem()] });
    vi.mocked(api.run).mockResolvedValue(makeRunDetail());
    vi.mocked(api.answerEvaluations).mockResolvedValue({ ok: true, run_id: "run_1", evaluations: [] });
    vi.mocked(api.generateLlmAnswers).mockResolvedValue(generation);
    vi.mocked(api.evaluateAnswers).mockResolvedValue({ ok: true, evaluation: detail });
    renderLab();
    const user = userEvent.setup();
    const endpoint = await screen.findByLabelText("LLM endpoint URL");
    await user.type(endpoint, "http://127.0.0.1:11434/v1/chat/completions");
    await user.type(screen.getByLabelText("LLM model identifier"), "fixture-llm");
    const generate = screen.getByRole("button", { name: "Generate with LLM endpoint" });
    expect(generate).toBeDisabled();
    expect(api.generateLlmAnswers).not.toHaveBeenCalled();
    await user.click(screen.getByLabelText(/I confirm the selected questions and recorded evidence may be sent/));
    expect(generate).toBeEnabled();
    await user.click(generate);
    await waitFor(() =>
      expect(api.generateLlmAnswers).toHaveBeenCalledWith("run_1", {
        provider_id: "local-bm25",
        request_id: expect.stringMatching(/^lab-/),
        endpoint: "http://127.0.0.1:11434/v1/chat/completions",
        model: "fixture-llm",
        allow_content_upload: true,
        temperature: 0,
        max_tokens: 900,
      }, expect.any(AbortSignal)),
    );
    await screen.findByText("LLM-generated answers loaded");
    expect(screen.getByText(/Generated 27\/27 answers: 24 answered, 3 abstained, 1 generated claim/)).toBeInTheDocument();
    expect(screen.getByText("LLM-generated answers from the configured endpoint")).toBeInTheDocument();
    expect(screen.getByText("Review generated LLM answers (27)")).toBeInTheDocument();
    expect(screen.getByText("LLM-generated fixture answer for the first selected query.")).toBeInTheDocument();
    expect(screen.getByText(/rank 1, 2/)).toBeInTheDocument();
    expect(screen.getByText(/An LLM-generated claim with two cited evidence items\./)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Download LLM generated answers JSON" })).toBeEnabled();
    expect(api.generateExtractiveAnswers).not.toHaveBeenCalled();
    const submit = screen.getByRole("button", { name: "Evaluate answers" });
    await waitFor(() => expect(submit).toBeEnabled());
    await user.click(submit);
    await waitFor(() =>
      expect(api.evaluateAnswers).toHaveBeenCalledWith("run_1", {
        provider_id: "local-bm25",
        answers: generation.document,
        allow_partial: false,
      }),
    );
  });

  it("clears LLM-generated answers and consent when the provider changes", async () => {
    const generation = makeLlmGeneration();
    const runDetail = makeRunDetail({
      providers: [
        { provider_id: "local-bm25", name: "BM25 baseline" },
        { provider_id: "local-hybrid", name: "Hybrid RRF baseline" },
      ],
    });
    vi.mocked(api.runs).mockResolvedValue({ ok: true, runs: [makeRunListItem()] });
    vi.mocked(api.run).mockResolvedValue(runDetail);
    vi.mocked(api.answerEvaluations).mockResolvedValue({ ok: true, run_id: "run_1", evaluations: [] });
    vi.mocked(api.generateLlmAnswers).mockResolvedValue(generation);
    renderLab();
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("LLM endpoint URL"), "http://127.0.0.1:11434/v1/chat/completions");
    await user.type(screen.getByLabelText("LLM model identifier"), "fixture-llm");
    await user.click(screen.getByLabelText(/I confirm the selected questions and recorded evidence may be sent/));
    const generate = screen.getByRole("button", { name: "Generate with LLM endpoint" });
    await user.click(generate);
    await screen.findByText("LLM-generated answers loaded");
    expect(screen.getByRole("button", { name: "Evaluate answers" })).toBeEnabled();
    await user.selectOptions(screen.getByLabelText("Provider"), "local-hybrid");
    await waitFor(() => expect(screen.queryByText("LLM-generated answers loaded")).not.toBeInTheDocument());
    expect(screen.getByRole("button", { name: "Evaluate answers" })).toBeDisabled();
    expect(screen.getByLabelText(/I confirm the selected questions and recorded evidence may be sent/)).not.toBeChecked();
  });

  it("locks the run, provider and file controls while an LLM generation request is pending", async () => {
    const generation = makeLlmGeneration();
    let resolveGeneration: (value: LLMAnswerGenerationResult) => void = () => undefined;
    vi.mocked(api.generateLlmAnswers).mockReturnValue(
      new Promise<LLMAnswerGenerationResult>((resolve) => {
        resolveGeneration = resolve;
      }),
    );
    vi.mocked(api.runs).mockResolvedValue({ ok: true, runs: [makeRunListItem()] });
    vi.mocked(api.run).mockResolvedValue(makeRunDetail());
    vi.mocked(api.answerEvaluations).mockResolvedValue({ ok: true, run_id: "run_1", evaluations: [] });
    renderLab();
    const user = userEvent.setup();
    const llmEndpointInput = await screen.findByLabelText("LLM endpoint URL");
    const llmModelInput = screen.getByLabelText("LLM model identifier");
    const llmConsentInput = screen.getByLabelText(
      /I confirm the selected questions and recorded evidence may be sent/,
    );
    await user.type(llmEndpointInput, "http://127.0.0.1:11434/v1/chat/completions");
    await user.type(llmModelInput, "fixture-llm");
    await user.click(llmConsentInput);
    const generate = screen.getByRole("button", { name: "Generate with LLM endpoint" });
    const runSelect = screen.getByLabelText("Run with retrieval evidence");
    const providerSelect = screen.getByLabelText("Provider");
    const fileInput = screen.getByLabelText("Answer-artifact JSON");
    await user.click(generate);
    await waitFor(() => expect(api.generateLlmAnswers).toHaveBeenCalledTimes(1));
    expect(runSelect).toBeDisabled();
    expect(providerSelect).toBeDisabled();
    expect(fileInput).toBeDisabled();
    expect(llmEndpointInput).toBeDisabled();
    expect(llmModelInput).toBeDisabled();
    expect(llmConsentInput).toBeDisabled();
    expect(screen.getByText(/Navigating away does not cancel this request/)).toBeInTheDocument();
    expect(screen.getByRole("status")).not.toHaveTextContent(/\d+s elapsed/);
    expect(screen.getByText(/\d+s elapsed\./)).toHaveAttribute("aria-hidden", "true");
    resolveGeneration(generation);
    await screen.findByText("LLM-generated answers loaded");
    await waitFor(() => expect(runSelect).not.toBeDisabled());
    expect(providerSelect).not.toBeDisabled();
    expect(fileInput).not.toBeDisabled();
    expect(llmEndpointInput).not.toBeDisabled();
    expect(llmModelInput).not.toBeDisabled();
    expect(llmConsentInput).not.toBeDisabled();
  });

  it("stops waiting for a pending LLM generation request and shows the server-work caveat", async () => {
    let capturedSignal: AbortSignal | undefined;
    vi.mocked(api.generateLlmAnswers).mockImplementation((_runId, _payload, signal) => {
      capturedSignal = signal;
      return new Promise<LLMAnswerGenerationResult>((_resolve, reject) => {
        signal?.addEventListener("abort", () => reject(Object.assign(new Error("aborted"), { name: "AbortError" })));
      });
    });
    vi.mocked(api.runs).mockResolvedValue({ ok: true, runs: [makeRunListItem()] });
    vi.mocked(api.run).mockResolvedValue(makeRunDetail());
    vi.mocked(api.answerEvaluations).mockResolvedValue({ ok: true, run_id: "run_1", evaluations: [] });
    renderLab();
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("LLM endpoint URL"), "http://127.0.0.1:11434/v1/chat/completions");
    await user.type(screen.getByLabelText("LLM model identifier"), "fixture-llm");
    await user.click(screen.getByLabelText(/I confirm the selected questions and recorded evidence may be sent/));
    await user.click(screen.getByRole("button", { name: "Generate with LLM endpoint" }));
    await waitFor(() => expect(api.generateLlmAnswers).toHaveBeenCalledTimes(1));
    expect(capturedSignal).toBeDefined();
    expect(capturedSignal?.aborted).toBe(false);
    const pendingUnload = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(pendingUnload);
    expect(pendingUnload.defaultPrevented).toBe(true);
    await user.click(screen.getByRole("button", { name: "Stop waiting for LLM request" }));
    expect(capturedSignal?.aborted).toBe(true);
    expect(await screen.findByText("Stopped waiting for LLM answer generation")).toBeInTheDocument();
    expect(screen.getByText(/server may still finish generating answers/)).toBeInTheDocument();
    await waitFor(() => expect(screen.queryByRole("button", { name: "Stop waiting for LLM request" })).not.toBeInTheDocument());
    const settledUnload = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(settledUnload);
    expect(settledUnload.defaultPrevented).toBe(false);
    expect(api.generateLlmAnswers).toHaveBeenCalledTimes(1);
    vi.mocked(api.generateLlmAnswers).mockResolvedValue(makeLlmGeneration());
    await user.click(screen.getByRole("button", { name: "Generate with LLM endpoint" }));
    await screen.findByText("LLM-generated answers loaded");
    await waitFor(() => expect(screen.queryByText("Stopped waiting for LLM answer generation")).not.toBeInTheDocument());
    expect(api.generateLlmAnswers).toHaveBeenCalledTimes(2);
  });

  it("locks the other generation path and judge consent while extractive generation is pending", async () => {
    const extraction = makeExtractiveGeneration();
    let resolveExtraction: (value: ExtractiveAnswerGenerationResult) => void = () => undefined;
    vi.mocked(api.generateExtractiveAnswers).mockReturnValue(
      new Promise<ExtractiveAnswerGenerationResult>((resolve) => {
        resolveExtraction = resolve;
      }),
    );
    vi.mocked(api.runs).mockResolvedValue({ ok: true, runs: [makeRunListItem()] });
    vi.mocked(api.run).mockResolvedValue(makeRunDetail());
    vi.mocked(api.answerEvaluations).mockResolvedValue({ ok: true, run_id: "run_1", evaluations: [] });
    renderLab();
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("LLM endpoint URL"), "http://127.0.0.1:11434/v1/chat/completions");
    await user.type(screen.getByLabelText("LLM model identifier"), "fixture-llm");
    await user.type(screen.getByLabelText("Judge endpoint URL"), "http://127.0.0.1:11434/v1/chat/completions");
    await user.type(screen.getByLabelText("Judge model identifier"), "fixture-judge");
    const llmConsent = screen.getByLabelText(/I confirm the selected questions and recorded evidence may be sent/);
    const judgeConsent = screen.getByLabelText(
      /I confirm the loaded answer artifact, its claims and the recorded evidence may be sent/,
    );
    const generate = screen.getByRole("button", { name: "Generate extractive answers" });
    await waitFor(() => expect(generate).toBeEnabled());
    await user.click(generate);
    await waitFor(() => expect(api.generateExtractiveAnswers).toHaveBeenCalledTimes(1));
    expect(screen.getByLabelText("LLM endpoint URL")).toBeDisabled();
    expect(screen.getByLabelText("LLM model identifier")).toBeDisabled();
    expect(llmConsent).toBeDisabled();
    expect(screen.getByLabelText("Judge endpoint URL")).toBeDisabled();
    expect(screen.getByLabelText("Judge model identifier")).toBeDisabled();
    expect(judgeConsent).toBeDisabled();
    expect(screen.getByRole("button", { name: "Generate with LLM endpoint" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Run LLM judge on loaded answers" })).toBeDisabled();
    resolveExtraction(extraction);
    await screen.findByText("Extractive baseline answers loaded");
    expect(llmConsent).not.toBeChecked();
    expect(judgeConsent).not.toBeChecked();
    expect(screen.getByRole("button", { name: "Generate with LLM endpoint" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Run LLM judge on loaded answers" })).toBeDisabled();
  });

  it("applies a newly created judge focus once and preserves a later manual selection after refetch", async () => {
    const first = makeJudgeDetail();
    const second = JSON.parse(JSON.stringify(first)) as JudgeEvaluationDetail;
    second.id = `${first.id}_second`;
    second.result.evaluation_id = second.id;
    vi.mocked(api.judgeEvaluations).mockImplementation(async () => ({
      ok: true,
      run_id: "run_1",
      evaluations: [judgeListItem(first), judgeListItem(second)],
    }));
    vi.mocked(api.judgeEvaluation).mockImplementation(async (evaluationId: string) => ({
      ok: true,
      evaluation: evaluationId === second.id ? second : first,
    }));
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <StoredJudgeEstimates runId="run_1" queryTextById={new Map()} focusId={first.id} />
      </QueryClientProvider>,
    );
    const user = userEvent.setup();
    const select = (await screen.findByLabelText("Stored judge evaluation")) as HTMLSelectElement;
    await waitFor(() => expect(select.value).toBe(first.id));
    await user.selectOptions(select, second.id);
    await waitFor(() => expect(select.value).toBe(second.id));
    await waitFor(() =>
      expect(api.judgeEvaluation).toHaveBeenCalledWith(second.id, expect.anything()),
    );
    await client.invalidateQueries({ queryKey: ["judgeEvaluations", "run_1"] });
    await waitFor(() => expect(api.judgeEvaluations).toHaveBeenCalledTimes(2));
    await waitFor(() => expect(select.value).toBe(second.id));
  });

  it("revokes LLM consent and clears prior success review when the endpoint changes", async () => {
    const generation = makeLlmGeneration();
    vi.mocked(api.generateLlmAnswers).mockResolvedValue(generation);
    vi.mocked(api.runs).mockResolvedValue({ ok: true, runs: [makeRunListItem()] });
    vi.mocked(api.run).mockResolvedValue(makeRunDetail());
    vi.mocked(api.answerEvaluations).mockResolvedValue({ ok: true, run_id: "run_1", evaluations: [] });
    renderLab();
    const user = userEvent.setup();
    const endpoint = await screen.findByLabelText("LLM endpoint URL");
    const consent = screen.getByLabelText(
      /I confirm the selected questions and recorded evidence may be sent/,
    );
    await user.type(endpoint, "http://127.0.0.1:11434/v1/chat/completions");
    await user.type(screen.getByLabelText("LLM model identifier"), "fixture-llm");
    await user.click(consent);
    const generate = screen.getByRole("button", { name: "Generate with LLM endpoint" });
    await user.click(generate);
    await screen.findByText("LLM-generated answers loaded");
    expect(consent).toBeChecked();
    await user.clear(endpoint);
    await user.type(endpoint, "http://127.0.0.1:11435/v1/chat/completions");
    expect(consent).not.toBeChecked();
    expect(generate).toBeDisabled();
    expect(screen.queryByText("LLM-generated answers loaded")).not.toBeInTheDocument();
    expect(screen.getByText("LLM-generated answers from the configured endpoint")).toBeInTheDocument();
    await user.click(consent);
    expect(generate).toBeEnabled();
  });

  it("shows an API failure from LLM generation without filling the answer-artifact slot", async () => {
    vi.mocked(api.runs).mockResolvedValue({ ok: true, runs: [makeRunListItem()] });
    vi.mocked(api.run).mockResolvedValue(makeRunDetail());
    vi.mocked(api.answerEvaluations).mockResolvedValue({ ok: true, run_id: "run_1", evaluations: [] });
    vi.mocked(api.generateLlmAnswers).mockRejectedValue(new Error("endpoint refused the request"));
    renderLab();
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("LLM endpoint URL"), "http://127.0.0.1:11434/v1/chat/completions");
    await user.type(screen.getByLabelText("LLM model identifier"), "fixture-llm");
    await user.click(screen.getByLabelText(/I confirm the selected questions and recorded evidence may be sent/));
    await user.click(screen.getByRole("button", { name: "Generate with LLM endpoint" }));
    expect(await screen.findByText("LLM answer generation failed")).toBeInTheDocument();
    expect(screen.getByText("endpoint refused the request")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Evaluate answers" })).toBeDisabled();
    expect(screen.queryByText("LLM-generated answers loaded")).not.toBeInTheDocument();
  });

  it("creates a judge evaluation from the loaded answer artifact and selects the stored result", async () => {
    const detail = makeJudgeDetail();
    const created = { ...judgeListItem(detail), result: detail.result };
    let stored = false;
    vi.mocked(api.runs).mockResolvedValue({ ok: true, runs: [makeRunListItem()] });
    vi.mocked(api.run).mockResolvedValue(makeRunDetail());
    vi.mocked(api.answerEvaluations).mockResolvedValue({ ok: true, run_id: "run_1", evaluations: [] });
    vi.mocked(api.judgeEvaluations).mockImplementation(async () => ({
      ok: true,
      run_id: "run_1",
      evaluations: stored ? [judgeListItem(detail)] : [],
    }));
    vi.mocked(api.judgeEvaluation).mockResolvedValue({ ok: true, evaluation: detail });
    vi.mocked(api.createJudgeEvaluation).mockImplementation(async () => {
      stored = true;
      return { ok: true, evaluation: created };
    });
    renderLab();
    const user = userEvent.setup();
    await user.upload(
      await screen.findByLabelText("Answer-artifact JSON"),
      new File([JSON.stringify(makeAnswerDocument())], "answers.json", { type: "application/json" }),
    );
    await screen.findByText("answers.json");
    await user.type(screen.getByLabelText("Judge endpoint URL"), "http://127.0.0.1:11434/v1/chat/completions");
    await user.type(screen.getByLabelText("Judge model identifier"), "fixture-judge");
    const repeats = screen.getByLabelText("Judge repeats (1–10)");
    await user.clear(repeats);
    await user.type(repeats, "2");
    const runJudge = screen.getByRole("button", { name: "Run LLM judge on loaded answers" });
    expect(runJudge).toBeDisabled();
    await user.click(
      screen.getByLabelText(/I confirm the loaded answer artifact, its claims and the recorded evidence may be sent/),
    );
    expect(runJudge).toBeEnabled();
    await user.click(runJudge);
    await waitFor(() =>
      expect(api.createJudgeEvaluation).toHaveBeenCalledWith("run_1", {
        provider_id: "local-bm25",
        request_id: expect.stringMatching(/^lab-/),
        answers: makeAnswerDocument(),
        endpoint: "http://127.0.0.1:11434/v1/chat/completions",
        model: "fixture-judge",
        allow_content_upload: true,
        repeats: 2,
      }, expect.any(AbortSignal)),
    );
    expect(await screen.findByText("LLM-judge evaluation stored")).toBeInTheDocument();
    expect(await screen.findByText("Uncalibrated · single judge")).toBeInTheDocument();
    await waitFor(() =>
      expect(api.judgeEvaluation).toHaveBeenCalledWith("judge_20261219T100000_abcdef", expect.anything()),
    );
  });

  it("stops waiting for a pending judge request and shows the server-work caveat", async () => {
    let capturedSignal: AbortSignal | undefined;
    vi.mocked(api.runs).mockResolvedValue({ ok: true, runs: [makeRunListItem()] });
    vi.mocked(api.run).mockResolvedValue(makeRunDetail());
    vi.mocked(api.answerEvaluations).mockResolvedValue({ ok: true, run_id: "run_1", evaluations: [] });
    vi.mocked(api.judgeEvaluations).mockResolvedValue({ ok: true, run_id: "run_1", evaluations: [] });
    vi.mocked(api.createJudgeEvaluation).mockImplementation((_runId, _payload, signal) => {
      capturedSignal = signal;
      return new Promise((_resolve, reject) => {
        signal?.addEventListener("abort", () => reject(Object.assign(new Error("aborted"), { name: "AbortError" })));
      });
    });
    renderLab();
    const user = userEvent.setup();
    await user.upload(
      await screen.findByLabelText("Answer-artifact JSON"),
      new File([JSON.stringify(makeAnswerDocument())], "answers.json", { type: "application/json" }),
    );
    await screen.findByText("answers.json");
    await user.type(screen.getByLabelText("Judge endpoint URL"), "http://127.0.0.1:11434/v1/chat/completions");
    await user.type(screen.getByLabelText("Judge model identifier"), "fixture-judge");
    await user.click(
      screen.getByLabelText(/I confirm the loaded answer artifact, its claims and the recorded evidence may be sent/),
    );
    await user.click(screen.getByRole("button", { name: "Run LLM judge on loaded answers" }));
    await waitFor(() => expect(api.createJudgeEvaluation).toHaveBeenCalledTimes(1));
    expect(capturedSignal).toBeDefined();
    expect(capturedSignal?.aborted).toBe(false);
    await user.click(screen.getByRole("button", { name: "Stop waiting for LLM request" }));
    expect(capturedSignal?.aborted).toBe(true);
    expect(await screen.findByText("Stopped waiting for the judge request")).toBeInTheDocument();
    expect(screen.getByText(/may still finish and save this judge evaluation/)).toBeInTheDocument();
    await waitFor(() => expect(screen.queryByRole("button", { name: "Stop waiting for LLM request" })).not.toBeInTheDocument());
    expect(api.createJudgeEvaluation).toHaveBeenCalledTimes(1);
  });

  it("disables judge creation without an answer artifact or consent and when partial coverage is allowed", async () => {
    vi.mocked(api.runs).mockResolvedValue({ ok: true, runs: [makeRunListItem()] });
    vi.mocked(api.run).mockResolvedValue(makeRunDetail());
    vi.mocked(api.answerEvaluations).mockResolvedValue({ ok: true, run_id: "run_1", evaluations: [] });
    vi.mocked(api.judgeEvaluations).mockResolvedValue({ ok: true, run_id: "run_1", evaluations: [] });
    renderLab();
    const user = userEvent.setup();
    const runJudge = await screen.findByRole("button", { name: "Run LLM judge on loaded answers" });
    expect(runJudge).toBeDisabled();
    await user.type(screen.getByLabelText("Judge endpoint URL"), "http://127.0.0.1:11434/v1/chat/completions");
    await user.type(screen.getByLabelText("Judge model identifier"), "fixture-judge");
    await user.click(
      screen.getByLabelText(/I confirm the loaded answer artifact, its claims and the recorded evidence may be sent/),
    );
    expect(runJudge).toBeDisabled();
    expect(screen.getByText("Load an answer-artifact document first.")).toBeInTheDocument();
    await user.upload(
      screen.getByLabelText("Answer-artifact JSON"),
      new File([JSON.stringify(makeAnswerDocument())], "answers.json", { type: "application/json" }),
    );
    await screen.findByText("answers.json");
    const judgeConsent = screen.getByLabelText(
      /I confirm the loaded answer artifact, its claims and the recorded evidence may be sent/,
    );
    expect(judgeConsent).not.toBeChecked();
    expect(runJudge).toBeDisabled();
    await user.click(judgeConsent);
    await waitFor(() => expect(runJudge).toBeEnabled());
    await user.click(screen.getByLabelText(/Allow partial coverage/));
    await waitFor(() => expect(runJudge).toBeDisabled());
    expect(screen.getByText(/The judge requires full selected-query coverage/)).toBeInTheDocument();
    expect(api.createJudgeEvaluation).not.toHaveBeenCalled();
  });

  it("clears the prior run's stored judge detail while the newly selected run loads", async () => {
    const detail = makeJudgeDetail();
    let resolveSecond: (value: { ok: boolean; run_id: string; evaluations: JudgeEvaluationListItem[] }) => void =
      () => undefined;
    vi.mocked(api.runs).mockResolvedValue({
      ok: true,
      runs: [makeRunListItem(), makeRunListItem({ id: "run_2", name: "Second UI benchmark" })],
    });
    vi.mocked(api.run).mockImplementation(async (runId: string) =>
      runId === "run_2" ? { ...makeRunDetail(), id: "run_2" } : makeRunDetail(),
    );
    vi.mocked(api.answerEvaluations).mockImplementation(async (runId: string) => ({
      ok: true,
      run_id: runId,
      evaluations: [],
    }));
    vi.mocked(api.judgeEvaluations).mockImplementation((runId: string) =>
      runId === "run_1"
        ? Promise.resolve({ ok: true, run_id: "run_1", evaluations: [judgeListItem(detail)] })
        : new Promise((resolve) => {
            resolveSecond = resolve;
          }),
    );
    vi.mocked(api.judgeEvaluation).mockResolvedValue({ ok: true, evaluation: detail });
    renderLab();
    const user = userEvent.setup();
    await screen.findByText("Uncalibrated · single judge");
    await user.selectOptions(screen.getByLabelText("Run with retrieval evidence"), "run_2");
    await waitFor(() =>
      expect(api.judgeEvaluations).toHaveBeenCalledWith("run_2", expect.anything()),
    );
    expect(screen.getByText("Loading stored judge estimates…")).toBeInTheDocument();
    expect(screen.queryByText("Uncalibrated · single judge")).not.toBeInTheDocument();
    resolveSecond({ ok: true, run_id: "run_2", evaluations: [] });
    await screen.findByText(/No judge estimates are stored for this run/);
  });

  it("keeps loaded stored judge estimates and warns when their list refresh fails", async () => {
    const detail = makeJudgeDetail();
    vi.mocked(api.judgeEvaluations)
      .mockResolvedValueOnce({ ok: true, run_id: "run_1", evaluations: [judgeListItem(detail)] })
      .mockRejectedValueOnce(new Error("judge list refresh failed"));
    vi.mocked(api.judgeEvaluation).mockResolvedValue({ ok: true, evaluation: detail });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <StoredJudgeEstimates runId="run_1" queryTextById={new Map()} />
      </QueryClientProvider>,
    );
    expect(await screen.findByLabelText("Stored judge evaluation")).toBeInTheDocument();
    await act(async () => {
      await client.invalidateQueries({ queryKey: ["judgeEvaluations"] });
    });
    await waitFor(() => expect(api.judgeEvaluations).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("Stored judge estimates refresh interrupted")).toBeInTheDocument();
    expect(screen.getByLabelText("Stored judge evaluation")).toBeInTheDocument();
  });

  it("keeps loaded judge evaluation detail and warns when its refresh fails", async () => {
    const detail = makeJudgeDetail();
    vi.mocked(api.judgeEvaluations).mockResolvedValue({
      ok: true,
      run_id: "run_1",
      evaluations: [judgeListItem(detail)],
    });
    vi.mocked(api.judgeEvaluation)
      .mockResolvedValueOnce({ ok: true, evaluation: detail })
      .mockRejectedValueOnce(new Error("judge detail refresh failed"));
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <StoredJudgeEstimates runId="run_1" queryTextById={new Map()} />
      </QueryClientProvider>,
    );
    expect(await screen.findByText("Uncalibrated · single judge")).toBeInTheDocument();
    await waitFor(() => expect(api.judgeEvaluation).toHaveBeenCalledTimes(1));
    await act(async () => {
      await client.invalidateQueries({ queryKey: ["judgeEvaluation"] });
    });
    await waitFor(() => expect(api.judgeEvaluation).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("Stored judge evaluation refresh interrupted")).toBeInTheDocument();
    expect(screen.getByText("Uncalibrated · single judge")).toBeInTheDocument();
    expect(screen.getByText("Faithfulness (claim support)")).toBeInTheDocument();
  });

  it("keeps loaded run providers and warns when the run-detail refresh fails", async () => {
    vi.mocked(api.runs).mockResolvedValue({ ok: true, runs: [makeRunListItem()] });
    vi.mocked(api.run)
      .mockResolvedValueOnce(makeRunDetail())
      .mockRejectedValueOnce(new Error("run detail refresh failed"));
    vi.mocked(api.answerEvaluations).mockResolvedValue({ ok: true, run_id: "run_1", evaluations: [] });
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    renderLab(queryClient);
    expect(await screen.findByLabelText("Provider")).toBeInTheDocument();
    await waitFor(() => expect(api.run).toHaveBeenCalledTimes(1));
    await act(async () => {
      await queryClient.invalidateQueries({ queryKey: ["run", "run_1"] });
    });
    await waitFor(() => expect(api.run).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("Run providers refresh interrupted")).toBeInTheDocument();
    expect(screen.getByLabelText("Provider")).toBeInTheDocument();
    expect(screen.getByRole("option", { name: /BM25 baseline/ })).toBeInTheDocument();
  });

  it("displays stored uncalibrated judge estimates and per-query detail read-only", async () => {
    const detail = makeJudgeDetail();
    vi.mocked(api.runs).mockResolvedValue({ ok: true, runs: [makeRunListItem()] });
    vi.mocked(api.run).mockResolvedValue(makeRunDetail());
    vi.mocked(api.answerEvaluations).mockResolvedValue({ ok: true, run_id: "run_1", evaluations: [] });
    vi.mocked(api.judgeEvaluations).mockResolvedValue({
      ok: true,
      run_id: "run_1",
      evaluations: [judgeListItem(detail)],
    });
    vi.mocked(api.judgeEvaluation).mockResolvedValue({ ok: true, evaluation: detail });
    renderLab();

    await screen.findByRole("heading", { name: "Stored LLM-judge estimates (experimental)" });
    await screen.findByText("Uncalibrated · single judge");
    expect(screen.getByText(/fixture-judge-1 · 2 repeats · prompt judge-rubric-v1/)).toBeInTheDocument();
    expect(screen.getByText("Faithfulness (claim support)")).toBeInTheDocument();
    expect(screen.getAllByText("0.750").length).toBeGreaterThan(0);
    expect(screen.getByText(/Raw modal agreement/)).toBeInTheDocument();
    expect(screen.getAllByText(/Fleiss/).length).toBeGreaterThan(0);
    expect(screen.getAllByText("0.250").length).toBeGreaterThan(0);
    expect(screen.getByText("Per-query judge estimates (2)")).toBeInTheDocument();
    expect(screen.getAllByText("q-1").length).toBeGreaterThan(0);
    expect(screen.getByRole("button", { name: "Run LLM judge on loaded answers" })).toBeDisabled();
    expect(api.createJudgeEvaluation).not.toHaveBeenCalled();
    await waitFor(() =>
      expect(api.judgeEvaluation).toHaveBeenCalledWith("judge_20261219T100000_abcdef", expect.anything()),
    );
  });
});


describe("StoredJudgeEstimates human annotation interface", () => {
  it("loads append-only annotation history and appends an explicit override without editing originals", async () => {
    const detail = makeJudgeDetail();
    const evaluationId = detail.id;
    vi.mocked(api.judgeEvaluations).mockResolvedValue({
      ok: true, run_id: "run_1", evaluations: [judgeListItem(detail)],
    });
    vi.mocked(api.judgeEvaluation).mockResolvedValue({ ok: true, evaluation: detail });
    const report = {
      ok: true,
      schema: "copilot-rag-benchmark-judge-overrides-v1",
      judge_evaluation_id: evaluationId,
      run_id: "run_1",
      queries: [{
        query_id: "q-1",
        original_metrics: { faithfulness: 0.75, answer_relevance: 1 },
        effective_metrics: { faithfulness: 0.75, answer_relevance: 1 },
        human_decision: null, human_reviewer: null, override_id: null, overridden_fields: [],
      }],
      history: [],
      counts: { history_records: 0, queries_confirmed: 0, queries_overridden: 0 },
      limitations: ["Original stored judge estimates are immutable and never edited by overrides."],
    };
    vi.mocked(api.judgeOverrideReport).mockResolvedValue(report);
    vi.mocked(api.createJudgeOverride).mockResolvedValue({
      ok: true,
      override: {
        id: "override_1", judge_evaluation_id: evaluationId, run_id: "run_1", query_id: "q-1",
        reviewer: "human-reviewer", decision: "override", faithfulness: 0.9, answer_relevance: null,
        rationale: "Evidence review", created_at: "2026-12-19T10:05:00+00:00",
      },
      effective: report,
    });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <StoredJudgeEstimates runId="run_1" queryTextById={new Map()} />
      </QueryClientProvider>,
    );
    const user = userEvent.setup();
    await screen.findByText("Uncalibrated · single judge");
    await user.click(screen.getByRole("button", { name: "Load human annotations" }));
    expect(await screen.findByText(/0 queries confirmed · 0 overridden · 0 append-only history records/)).toBeInTheDocument();
    expect(screen.getByText(/Original stored judge estimates are immutable/)).toBeInTheDocument();
    await user.type(screen.getByLabelText("Reviewer"), "human-reviewer");
    await user.selectOptions(screen.getByLabelText("Decision"), "override");
    await user.type(screen.getByLabelText("Human faithfulness (0–1)"), "0.9");
    await user.type(screen.getByLabelText("Rationale (required)"), "Evidence review");
    await user.click(screen.getByRole("button", { name: "Append human annotation" }));
    await waitFor(() => expect(api.createJudgeOverride).toHaveBeenCalledWith(
      evaluationId,
      { query_id: "q-1", reviewer: "human-reviewer", decision: "override", rationale: "Evidence review", faithfulness: 0.9 },
    ));
    expect(await screen.findByText(/Human annotation appended. Original judge estimates remain unchanged/)).toBeInTheDocument();
  });
  it("isolates annotation drafts by query and keeps B's draft when A's delayed save finishes", async () => {
    vi.mocked(api.createJudgeOverride).mockClear();
    const detail = makeJudgeDetail();
    const evaluationId = detail.id;
    vi.mocked(api.judgeEvaluations).mockResolvedValue({
      ok: true, run_id: "run_1", evaluations: [judgeListItem(detail)],
    });
    vi.mocked(api.judgeEvaluation).mockResolvedValue({ ok: true, evaluation: detail });
    const report = {
      ok: true,
      schema: "copilot-rag-benchmark-judge-overrides-v1",
      judge_evaluation_id: evaluationId,
      run_id: "run_1",
      queries: [],
      history: [],
      counts: { history_records: 0, queries_confirmed: 0, queries_overridden: 0 },
      limitations: ["Original stored judge estimates are immutable and never edited by overrides."],
    };
    vi.mocked(api.judgeOverrideReport).mockResolvedValue(report);
    let resolveFirst!: (value: Awaited<ReturnType<typeof api.createJudgeOverride>>) => void;
    const delayed = new Promise<Awaited<ReturnType<typeof api.createJudgeOverride>>>((resolve) => {
      resolveFirst = resolve;
    });
    vi.mocked(api.createJudgeOverride).mockReturnValueOnce(delayed).mockResolvedValue({
      ok: true,
      override: {
        id: "override_b", judge_evaluation_id: evaluationId, run_id: "run_1", query_id: "q-2",
        reviewer: "B-reviewer", decision: "override", faithfulness: 0.4, answer_relevance: null,
        rationale: "B rationale", created_at: "2026-12-19T10:06:00+00:00",
      },
      effective: report,
    });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <StoredJudgeEstimates runId="run_1" queryTextById={new Map()} />
      </QueryClientProvider>,
    );
    const user = userEvent.setup();
    await screen.findByText("Uncalibrated · single judge");
    await user.click(screen.getByRole("button", { name: "Load human annotations" }));
    await screen.findByText(/Original stored judge estimates are immutable/);
    await user.type(screen.getByLabelText("Reviewer"), "A-reviewer");
    await user.selectOptions(screen.getByLabelText("Decision"), "override");
    await user.type(screen.getByLabelText("Human faithfulness (0–1)"), "0.9");
    await user.type(screen.getByLabelText("Rationale (required)"), "A rationale");
    await user.click(screen.getByRole("button", { name: "Append human annotation" }));
    await waitFor(() => expect(api.createJudgeOverride).toHaveBeenCalledTimes(1));
    expect(api.createJudgeOverride).toHaveBeenLastCalledWith(evaluationId, expect.objectContaining({
      query_id: "q-1", reviewer: "A-reviewer", rationale: "A rationale", faithfulness: 0.9,
    }));

    // Switch while A's mutation is pending: B starts clean.
    await user.selectOptions(screen.getByLabelText("Query"), "q-2");
    expect(screen.getByLabelText("Reviewer")).toHaveValue("");
    expect(screen.getByLabelText("Rationale (required)")).toHaveValue("");
    expect(screen.queryByLabelText("Human faithfulness (0–1)")).not.toBeInTheDocument();
    await user.type(screen.getByLabelText("Reviewer"), "B-reviewer");
    await user.selectOptions(screen.getByLabelText("Decision"), "override");
    await user.type(screen.getByLabelText("Human faithfulness (0–1)"), "0.4");
    await user.type(screen.getByLabelText("Rationale (required)"), "B rationale");
    resolveFirst({
      ok: true,
      override: {
        id: "override_a", judge_evaluation_id: evaluationId, run_id: "run_1", query_id: "q-1",
        reviewer: "A-reviewer", decision: "override", faithfulness: 0.9, answer_relevance: null,
        rationale: "A rationale", created_at: "2026-12-19T10:05:00+00:00",
      },
      effective: report,
    });
    await waitFor(() => expect(screen.getByRole("button", { name: "Append human annotation" })).toBeEnabled());
    // A's completion message belongs to A, not to the selected B draft.
    expect(screen.queryByText(/Human annotation appended/)).not.toBeInTheDocument();
    expect(screen.getByLabelText("Reviewer")).toHaveValue("B-reviewer");
    expect(screen.getByLabelText("Rationale (required)")).toHaveValue("B rationale");
    expect(screen.getByLabelText("Human faithfulness (0–1)")).toHaveValue("0.4");
    await user.click(screen.getByRole("button", { name: "Append human annotation" }));
    await waitFor(() => expect(api.createJudgeOverride).toHaveBeenCalledTimes(2));
    expect(api.createJudgeOverride).toHaveBeenLastCalledWith(evaluationId, expect.objectContaining({
      query_id: "q-2", reviewer: "B-reviewer", rationale: "B rationale", faithfulness: 0.4,
    }));
  });
});
