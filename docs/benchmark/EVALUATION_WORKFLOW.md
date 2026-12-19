# Read-only evaluation workflow

`copilot-rag-benchmark evaluation-workflow RUN_ID --provider PROVIDER_ID [--answers-sha256 SHA] --json` joins already-persisted artifacts for one provider in one terminal run. The equivalent authenticated API route is `GET /api/runs/{run_id}/evaluation-workflow?provider_id=PROVIDER_ID[&answers_sha256=SHA]`.

The report has one schema (`copilot-rag-benchmark-evaluation-workflow-v1`) with separate stages:

1. **Retrieval** — persisted provider metric summaries, latency, throughput, observed cost/unknown coverage and failure breakdown.
2. **Generation** — the selected stored answer artifact hash and latest answer producer metadata. Generation latency and monetary cost are not recorded; they remain `null`, never estimated.
3. **Deterministic answer and citation checks** — stored evaluation coverage and structural/lexical summaries, including citation-in-context/coverage and reference-overlap metrics. These do not establish semantic correctness or completeness.
4. **Uncalibrated judge estimates** — stored judge evaluation coverage/identity/summary, observed token usage (with explicit unknown-repeat counts), model/prompt/evidence order, and counts of appended human confirm/override annotations. Original judge estimates stay immutable; human annotations do not turn model estimates into consensus truth.

`latency_cost` repeats the measured retrieval latency/cost and explicit `not_recorded` generation/judge monetary cost. Usage sums retain observed tokens even if some repeats lack usage, with `usage_complete=false` and `repeats_without_usage`; they must not be treated as complete billing data. No blended/composite quality score is produced.

When stored artifacts have multiple `answers_sha256` values, pass `--answers-sha256` (or the query parameter) to select the intended chain; otherwise the command fails with the available hashes. Nonterminal runs, unknown providers and unknown hashes fail closed. The workflow is strictly read-only: it makes no network call, starts no generation/judge, and does not mutate records. No dedicated in-app workflow UI or live judge/generator validation is claimed.
