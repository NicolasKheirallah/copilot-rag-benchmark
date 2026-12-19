# Experimental LLM answer generation (CLI and stateless API)

`answers generate-llm` is an optional, opt-in producer of answer-artifact documents from one completed run/provider's recorded top-K evidence. It calls one OpenAI-compatible chat-completions endpoint per selected query. It is not an evaluator or a quality claim. It is exposed through the CLI, a stateless authenticated loopback API route, and an opt-in Evaluation Lab panel. All three remain experimental.

## What it sends

The request has one fixed system prompt (`llm-answer-v1`) and one JSON user message with exactly:

- `question`: the selected query text;
- `evidence`: items with `hit_rank` (1-based position in the displayed top-K list, **not** the provider's `RetrievedHit.rank`), `title`, `text`, `truncated`.

Evidence text is truncated to `--max-chars-per-evidence` (default 4,000); title plus text count toward `--max-context-chars` (default 24,000), after which later items are omitted. A long title can use the remaining context budget and leave no text from that item; the per-item `truncated` flag covers both fields. The message adds no tools, functions, retrieval loop, or hidden context. All text is untrusted data; prompt-level containment is not a security guarantee.

No transport is created until the caller passes `--allow-content-upload`. Non-loopback endpoints require HTTPS and a key in the environment variable named by `--api-key-env` (default `COPILOT_RAG_GENERATION_API_KEY`). Loopback HTTP is allowed. Embedded credentials, query strings, fragments and non-loopback plain HTTP are rejected. The key is placed only in the Authorization header and is never printed or included in the document/report. The shared HTTP transport does not follow redirects: a 3xx response is a typed HTTP error, so Authorization cannot be replayed to a different URL. The endpoint's retention and data policies remain the caller's responsibility.

## Command

```bash
uv run copilot-rag-benchmark answers generate-llm \
  --run <run-id> --provider local-bm25 \
  --endpoint http://127.0.0.1:11434/v1/chat/completions \
  --model local-answer-model \
  --allow-content-upload \
  --output generated-answers.json \
  --report-output generation-report.json
```

Optional decoding controls: `--temperature` (0–2), `--top-p`, `--max-tokens` (16–4096, default 900), `--seed`, `--timeout` (1–600 s, default 60). `--json` writes only the answer-artifact document to stdout. `--output` and `--report-output` must be different paths.

Generation needs a completed retrieval context for every selected query; this slice has no partial mode. It reports expected/generated coverage and refuses missing retrieval rather than guessing past a gap.

## Stateless API route

`POST /api/runs/{run_id}/llm-answers` returns the same in-memory generation and is the backend for the Evaluation Lab panel. It requires the normal bearer token (plus Host/Origin checks for POST) and a JSON body with:

- required `provider_id`, `endpoint`, `model` and boolean `allow_content_upload: true`;
- optional `temperature`, `top_p`, `max_tokens`, `seed`, `timeout_seconds`, `max_context_chars`, `max_chars_per_evidence`.

Unknown fields and wrong types are rejected. The route never accepts an env-variable name: for a remote endpoint it reads only the server's fixed `COPILOT_RAG_GENERATION_API_KEY`. Loopback HTTP needs no key. A response is `{ok: true, api_key_used, ...}` with `coverage`, `document`, `details` and limitations, but no generation/evaluation record is stored. `api_key_used` is a boolean presence flag, not a secret. Because it is synchronous, a full 27-query remote model run can take substantial time; no background job exists, but the Evaluation Lab panel shows elapsed time and a client-side Stop waiting control. The server may still finish the request. Upstream HTTP, network/timeout, malformed-envelope and invalid-output failures map to 502 with stable error codes. The generated document can still be submitted to the existing answer-evaluation API, which persists only the evaluation.

## Evaluation Lab panel

The Evaluation Lab shows an experimental **Generate answers with a configured LLM endpoint** panel. It requires an endpoint URL, model identifier, optional temperature (0–2) and max output tokens (16–4096), plus an explicit checkbox confirming the selected questions and recorded evidence may be sent to that endpoint. The generation button stays disabled until fields are valid and consent is checked. The page posts to `POST /api/runs/{run_id}/llm-answers` for the selected run/provider; it never asks for an API key and cannot choose an environment-variable name.

On success the returned document enters the same answer-artifact slot, a notice reports generated/answered/abstained/claim counts, an expandable review shows each answer and all cited ranks, and **Download LLM generated answers JSON** saves the document. **Evaluate answers** then uses the existing deterministic evaluation path. A failure shows an inline error and does not fill the slot. Changing provider clears LLM-generated output and consent; changing run resets it. Run/provider selects and the answer-artifact file input are locked while a generation or evaluation request is pending, so context cannot change mid-flight. The endpoint, model, temperature, max-token inputs and consent checkbox also lock during a pending LLM request. Editing the endpoint clears consent and the prior success review, so the user must re-confirm before sending to a changed destination. The panel is synchronous (one HTTP request; no job queue), but shows elapsed seconds and an accessible Stop waiting control that aborts the browser fetch, plus a beforeunload warning while pending. Copy states that server-side work may continue and results from a stopped request are not collected; in-app navigation is not blocked. No generation record or auto-evaluation is stored.

## Required model output

The endpoint message content must be exactly one JSON object, without code fences:

```json
{"status":"answered","answer_text":"...","claims":[{"text":"...","citations":[{"hit_rank":1,"quote":"..."}]}]}
```

- `status` is `answered` or `abstained`.
- `answered` requires non-empty `answer_text`; every generated claim must cite at least one `hit_rank`.
- `abstained` requires empty `answer_text` and an empty `claims` list.
- Citation ranks must be unique within a claim and within the evidence list shown to the model.
- `quote` is optional (≤2,000 chars); it is carried as producer-supplied quote text, not verified semantically.
- Extra fields, invalid JSON, wrong types, empty citations, duplicate ranks and out-of-range ranks make the run fail with `INVALID_LLM_GENERATION_OUTPUT`; the engine never invents missing claims or citations.

The engine assigns claim ids `claim-1`, `claim-2`, … in returned claim order and emits the ordinary `AnswerArtifactDocument` schema (`1.0`) for `answers evaluate` and `answers judge`. Those evaluators inspect the artifact independently; generation does not auto-evaluate.

Document `producer` records the generator id/version, prompt version and SHA-256, endpoint/model/decoding config, run and provider identity, per-query request SHA-256/response id/usage receipts, and limitations. `--report-output` adds the full report after a successful run: coverage, consent confirmation, per-query evidence inclusion metadata, raw model content, response ids and usage. Endpoint HTTP, network, malformed-envelope or invalid-output failures raise before any document/report is written; no partial per-query report is produced.

## Failure codes

- `LLM_GENERATION_HTTP_ERROR` — non-2xx response (includes HTTP status), including 3xx redirects that are never followed.
- `LLM_GENERATION_CALL_FAILED` — transport/network/timeout failure before a response.
- `MALFORMED_LLM_GENERATION_RESPONSE` — missing/unreadable message content.
- `INVALID_LLM_GENERATION_OUTPUT` — the content violates the strict answer/citation contract.
- `CONFIG_ERROR` — missing consent/key, invalid endpoint/config or incomplete selected retrieval coverage.

## Honest limits

- Only fake transports have run in the default gate; no live model endpoint is verified. The completed-run Playwright flow uses a fake loopback OpenAI-compatible server to exercise the Evaluation Lab panel end to end (27 requests, download and evaluate handoff).
- This is single-call generation: no repeat variance, rubric/provider comparison, calibration or safety guarantee.
- Valid JSON can still be wrong, hallucinated, biased or prompt-injected. Generated claims/citations are producer output, not human annotations or ground truth.
- Citation/quote checks are structural/lexical; optional judge scores remain uncalibrated model estimates.
- CLI outputs are caller-selected files; the API and Evaluation Lab return an in-memory response. Nothing is persisted by the generator. Provider-identity metadata on an imported artifact is unverified.

Gate G26 (`node scripts/verify-llm-answer-generation.mjs`) runs the focused CLI/module tests in `tests/test_llm_answer_generation.py`; G27 (`node scripts/verify-llm-answer-api.mjs`) runs the stateless API test in `tests/test_api.py`; G28 (`node scripts/verify-llm-answer-ui.mjs`) runs the Evaluation Lab tests.
