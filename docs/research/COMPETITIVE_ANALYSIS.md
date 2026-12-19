# Competitive Analysis

- **Status:** Phase 0 research — scoped review of official documentation, not a market census or benchmark
- **Research date:** 2026-12-18 (Europe/Stockholm)
- **Scope:** Ragas, DeepEval, TruLens, Arize Phoenix, LangSmith, BEIR-style harnesses, provider-native retrieval signals, adjacent retrieval components, and this project's proposed differentiation.

**Evidence rule:** Capability statements below are limited to what was visible on the cited official pages on the access date. "Not documented in reviewed pages" is not proof that a feature is absent. No competitor was installed or run; no comparative performance claim is made.

## Summary

The reviewed tools fall into different layers:

- **Evaluation libraries/frameworks:** Ragas, DeepEval, TruLens, Phoenix, and LangSmith provide evaluation and/or observability workflows around LLM/RAG/agents. Their documented focus is generally answer/context/trace evaluation, experiment management and monitoring.
- **Retrieval benchmark harness:** BEIR evaluates heterogeneous IR retrieval with standard IR metrics; it is a research benchmark and harness, not a Microsoft 365 connector benchmark.
- **Provider-native search evaluation signals:** Copilot Retrieval returns per-extract `relevanceScore`; Graph Search returns an ordinal `rank` and has no documented numeric relevance score; Work IQ `retrieve` returns an optional `relevanceScore` with undisclosed semantics. These are inputs to an evaluation, not a cross-provider evaluation harness.
- **Adjacent building blocks:** Qdrant, FAISS, Chroma and SentenceTransformers are retrieval/indexing/model components, not substitutes for a benchmark methodology.

**Proposed project position:** a local-first, provider-capability-aware benchmark that runs the **same judged query set and metric definitions** across Microsoft 365 retrieval surfaces and a user-supplied custom RAG system, while preserving each provider's score semantics, limits, provenance and evidence level. This positioning is a design goal, not a delivered capability.

## Comparison

| Option / category | What the reviewed official source establishes | Retrieval evaluation relevance | Microsoft 365 provider adapter documented? | Local desktop + CLI? | Relation to this project |
|---|---|---|---|---|---|
| **Ragas** | Documentation lists available RAG/agent metrics including Context Precision, Context Recall, Noise Sensitivity, Response Relevancy, Faithfulness and Factual Correctness; also traditional non-LLM metrics and test-data generation sections. [C1] | RAG/component metrics; evaluator-dependent for LLM-based metrics. The reviewed metrics page did not define a cross-retriever adapter or IR qrels pipeline. | Not documented in reviewed pages. | Not documented in reviewed pages. | Possible source of answer-level metric ideas or optional later integration; not a substitute for provider adapters and IR qrels. |
| **DeepEval** | Docs say `deepeval` offers "50+ SOTA, ready-to-use metrics"; almost all predefined metrics use LLM-as-a-judge; scores are 0–1 with a threshold; includes test cases, trajectory metrics and component metrics. [C2] | Strong candidate for CI-style LLM/RAG eval and judge workflows. No Microsoft retrieval adapter or IR benchmark harness documented in reviewed pages. | Not documented in reviewed pages. | Not documented in reviewed pages. | Complementary for answer/agent evaluation; this project should not compete on breadth of judge metrics. |
| **TruLens** | Official site describes evals and tracing for AI agents, OpenTelemetry-native; lists RAG triad metrics (groundedness, context relevance, answer relevance), agent metrics, leaderboards/version comparison and instrumentation examples. [C3] | Useful for traced app evaluation and experiment comparison. No provider-specific Microsoft retrieval adapter documented in reviewed pages. | Not documented in reviewed pages. | Not documented in reviewed pages. | Complementary observability/judging context; not the same as a deterministic judged-corpus retrieval comparison. |
| **Arize Phoenix** | README describes an open-source platform to trace, evaluate and improve AI agents; supports project evaluators, datasets/experiments, self-hosting, OpenInference instrumentation and OpenTelemetry; README states ELv2 licence. [C4][C5] | Trace-driven and dataset-based evaluation; strong observability loop. No Microsoft retrieval adapter or provider-capability benchmark documented in reviewed pages. | Not documented in reviewed pages. | Self-hosting is documented; not a local-first desktop + CLI app claim. | Complementary tracing/evaluation platform; overlap in experiments/observability, not in Microsoft provider normalization. |
| **LangSmith** | Evaluation concepts page describes offline datasets/examples/experiments and online evaluation; evaluators can be human, code, LLM-as-judge, decision, or pairwise; discusses development-to-production evaluation lifecycle. [C6] | Managed evaluation/tracing workflow with dataset experiments. No Microsoft retrieval adapter or IR metric definitions reviewed. | Not documented in reviewed pages. | Not documented as local-first desktop. | Useful mental model for dataset/experiment lifecycle; different deployment and provider scope. |
| **BEIR harness** | BEIR is a heterogeneous zero-shot IR benchmark of 18 public datasets in the paper; authors report BM25 is a robust baseline and that late-interaction/reranking methods were strongest on average at high compute cost. The code repo demonstrates NDCG@k, MAP@K, Recall@K, Precision@K and MRR and notes dataset licence responsibility. [C7][C8] | Directly relevant retrieval methodology and harness design; public academic corpora and standard metrics. | No Microsoft 365 connector or Copilot retrieval adapter documented in reviewed pages. | No desktop app context; research code. | Methodological reference and validation discipline; not a drop-in replacement for Microsoft 365 retrieval comparison. |
| **Provider-native search evaluation signals** | Copilot Retrieval: unordered extracts, normalized cosine `relevanceScore`, may be absent for connectors [R1]. Graph Search: default sorting differs by entity; `searchHit.rank` is ordinal, no numeric score documented [G2][G4]. Work IQ `retrieve`: optional `relevanceScore`, semantics not documented [W4]. | In-product relevance/order signals; not an independent judged benchmark. A provider's score cannot create ground truth for another provider. | Yes — these are the providers themselves. | N/A. | Inputs to be captured and translated, not a competitor to replace. |
| **This project (proposed)** | Research documents define multi-provider adapter boundary, fail-closed filters, explicit ranking policies, IR metrics, bootstrap CIs and evidence labels. No implementation or benchmark result exists yet. | Primary judged retrieval comparison across providers with shared queries/units/metrics; answer-level evaluation as a separate optional layer. | Design covers Copilot Retrieval, Graph Search and Work IQ `retrieve`; **not live-verified; no credentials**. | Design target: local-first desktop + CLI, fixtures, no cloud backend; not built/tested. | Differentiation: comparability and provenance across Microsoft providers and custom RAG, not a new universal LLM-evaluation framework. |

## Where this project proposes to differ

These are **design differentiators**, conditional on delivery and evidentiary support:

1. **Cross-provider comparability as the primary object.** One judged dataset and metric engine runs across Microsoft surfaces and a local custom-RAG adapter. The reviewed pages for Ragas, DeepEval, TruLens, Phoenix, LangSmith and BEIR do not document that combined Microsoft-provider comparison workflow. The contribution is the comparability contract: same queries, units, mapping, K, missing-data policy and paired uncertainty, not a novel Precision/Recall formula.
2. **Microsoft-specific semantics are first-class.** Data sources per call, unordered Copilot extracts, Graph Search's entity-dependent default sort and ordinal rank, Work IQ capabilities/strategy rules, preview status, delegated-only auth, admin consent, Copilot Credit billing unknowns, and KQL fail-open behaviour are explicit adapter concerns. Generic RAG-evaluation frameworks are not documented as handling these.
3. **Evidence and capability declarations.** A provider declaration separates documented capability, fixture-tested behaviour, live smoke and controlled validation; `live_verified=false` is explicit. This is meant to prevent a fixture demo from becoming a tenant-security or performance claim.
4. **Local-first desktop + CLI without a cloud backend.** The planned stack keeps datasets, judgments, raw captures and reports on the user's machine; a local engine serves both the desktop UI and command-line runs. Among the reviewed tools, Phoenix documents self-hosting and LangSmith describes a managed evaluation lifecycle; a local-first desktop exclusively built around these Microsoft retrieval surfaces is the project's stated design, not a claim that competitors cannot run locally.
5. **Reproducible ranking decisions.** Raw provider order, derived rank, tie-breaks, missing-score treatment and cross-provider score-kind separation are stored per result. This addresses a concrete risk in Retrieval/Work IQ outputs rather than promising a better opaque relevance model.
6. **Fixture-first development with explicit live gates.** Fixture mode and local custom-RAG runs can be exercised without a tenant; live runs are opt-in and separately labelled. This reduces onboarding friction and makes demonstration claims auditable.

## Where this project should not overclaim

- **Not a new standard IR metric suite.** P@K, Recall@K, MRR, MAP, nDCG and bootstrap are established methods; BEIR/`trec_eval` and textbooks predate this project. Novelty is the evaluation contract and provider adaptation.
- **Not "better than" general LLM-evaluation platforms.** Ragas/DeepEval/TruLens/Phoenix/LangSmith document broader answer/agent/judge capabilities. This project's initial scope is narrower and deliberately more deterministic at retrieval level.
- **Not evidence that competitors lack Microsoft support.** The reviewed pages did not document such support; absence from a limited docs review is not proof of absence from the product or an integration ecosystem.
- **Not a delivered differentiator yet.** No custom adapters, UI, engine metrics, tests or benchmark run existed as evidence in this research phase. "Planned" is the correct status.

## Build-vs-adapt choices suggested by the review

| Need | Suggested stance | Reason |
|---|---|---|
| Retrieval metrics and bootstrap | Own small, explicit implementation in the Python engine; cross-check against hand calculations and `trec_eval`-style definitions. | Deterministic, auditable, no dependency on an LLM judge for the primary claim. |
| Microsoft retrieval | Own adapters for Copilot Retrieval, Graph Search, Work IQ MCP. | Provider semantics and evidence handling are the differentiator; no reviewed generic adapter was found. |
| Answer-level evaluation | Keep out of the critical path for the retrieval benchmark; later integrate or import Ragas/DeepEval-style evaluators with versioned rubrics. | Avoids conflating retrieval quality with evaluator-dependent answer scores. |
| Tracing/observability | Use recorded run manifests and optionally export OpenTelemetry-compatible traces; consider OpenInference span conventions in a later phase. | Do not build a full observability platform; keep traceability local and simple. |
| Vector search/embedding components | Let the custom-RAG adapter define an implementation; do not select a vector database merely because a tool offers one. | Query/index choices must be declared; default baseline can remain lexical. |
| UI | Tauri + Fluent UI React v9, local engine boundary. | Fits desktop + CLI and local-first requirement; no cloud backend. See [FEASIBILITY_REPORT.md](FEASIBILITY_REPORT.md) and [FLUENT_DESIGN.md](FLUENT_DESIGN.md). |

## Adjacent components (not evaluation competitors)

| Component | What the reviewed official page says | Relevance / non-claim |
|---|---|---|
| **OpenTelemetry** | Documentation describes an observability framework/category with traces, metrics, logs, instrumentation and semantic conventions; "What is OpenTelemetry?" provides the conceptual entry point. [C9] | Potential standard for optional telemetry export. Does not define retrieval relevance metrics or Microsoft provider adapters. |
| **OpenInference** | Official site describes semantic conventions for AI application traces (agent steps, LLM calls, tools, retrievers, embeddings), instrumentation for multiple languages and vendor-agnostic OTLP. [C10] | Potential span schema for optional future tracing. Does not provide a benchmark harness. |
| **Qdrant** | Docs describe vector search / semantic search and the Qdrant Edge embedded engine; navigation lists dense/sparse/hybrid queries and filtering. [C11] | Possible local dense-retrieval implementation choice; not selected by this research and not an evaluation methodology. |
| **FAISS** | README describes similarity-search and clustering of dense vectors, CPU/GPU support, and says it includes supporting code for evaluation and parameter tuning. [C12] | Library for vector indices, not an IR benchmark with qrels and Microsoft connectors. |
| **Chroma** | Docs introduction describes storing embeddings with metadata, dense and sparse search, metadata filtering, and retrieval across text/images; claims broad embedding-model support. [C13] | Possible vector-store component; not selected. |
| **SentenceTransformers** | Docs cover sentence/cross/sparse/multi-vector encoders, embedding computation, semantic search and retrieve/re-rank examples. [C14] | Possible local embedding/reranking component; no built-in tenant-aware benchmark or provider comparison. |
| **`trec_eval`** | NIST/TREC page provides the official `trec_eval` package downloads. [T1] | Reference implementation for established IR measures; not a Microsoft 365 tool. |

## Decision

Proceed with a **narrow retrieval-comparison product** rather than a general LLM-evaluation suite. Borrow standard IR measurement discipline, keep answer-level LLM judging separate, make Microsoft adapter semantics and provenance the distinctive work, and treat existing evaluation/observability tools as complementary. Revisit this decision only with new evidence (user need, integration demand, or an official adapter that changes the build-vs-adapt trade-off).

## Sources

All URLs accessed **2026-12-18 (Europe/Stockholm)** via `web_fetch`; "fetched" means HTTP 200. Last-updated dates are shown when displayed; "not displayed" is not a guess.

| Tag | Title | URL | Last updated | Verification status |
|---|---|---|---|---|
| C1 | Ragas — List of available metrics | <https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/> | Not displayed | Fetched HTTP 200; metric list visible; page truncated by fetcher. |
| C2 | DeepEval — Introduction to LLM Evaluation Metrics | <https://deepeval.com/docs/metrics-introduction> | Not displayed | Fetched; 50+ metrics, LLM-as-a-judge, threshold and 0–1 score statements reviewed. |
| C3 | TruLens — Evals and tracing for AI agents | <https://www.trulens.org/> | Not displayed | Fetched; RAG triad, OTel-native and instrumentation content reviewed. |
| C4 | Arize Phoenix — What is Arize Phoenix? | <https://arize.com/docs/phoenix> | Not displayed | Fetched HTTP 200; page body minimal/truncated. |
| C5 | Arize Phoenix — README | <https://github.com/Arize-ai/phoenix> | Not displayed | Official repository README fetched via raw GitHub; trace/eval/experiment, self-hosting and ELv2 text reviewed. |
| C6 | LangSmith — Evaluation concepts | <https://docs.langchain.com/langsmith/evaluation-concepts> | Not displayed | Fetched; offline/online, datasets, experiments, evaluator types reviewed. |
| C7 | BEIR — arXiv abstract record | <https://arxiv.org/abs/2104.08663> | v4 2021-10-21 | Fetched; abstract and NeurIPS 2021 acceptance reviewed. |
| C8 | BEIR — repository README | <https://github.com/beir-cellar/beir> | Not displayed | Fetched via raw README; metrics example and dataset-licence disclaimer reviewed. |
| C9 | OpenTelemetry — What is OpenTelemetry? | <https://opentelemetry.io/docs/what-is-opentelemetry/> | Not displayed | Fetched HTTP 200; docs navigation and conceptual content present. |
| C10 | OpenInference — Telemetry for the AI Frontier | <https://openinf.dev/> | Not displayed | Fetched; semantic conventions, instrumentation and OTLP claims reviewed. |
| C11 | Qdrant — Documentation | <https://qdrant.tech/documentation/> | Not displayed | Fetched; vector-search overview and Edge description reviewed. |
| C12 | FAISS — README | <https://github.com/facebookresearch/faiss> | Not displayed | Fetched via raw README; similarity search/clustering and evaluation-support statement reviewed. |
| C13 | Chroma — Introduction | <https://docs.trychroma.com/docs/overview/introduction> | Not displayed | Fetched; embeddings/metadata/dense-sparse search description reviewed. |
| C14 | SentenceTransformers — Documentation | <https://sbert.net/> | Not displayed | Fetched; encoder types, semantic search and reranking navigation reviewed. |
| T1 | TREC `trec_eval` | <https://trec.nist.gov/trec_eval/> | Date created 2008-08-28 | Fetched; downloads page. |
| R1 | Overview of the Microsoft 365 Copilot Retrieval API | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/api/ai-services/retrieval/overview> | 2026-08-20 | Fetched; unordered results and score semantics reviewed. |
| G2 | Use the Microsoft Search API to query data | <https://learn.microsoft.com/en-us/graph/api/resources/search-api-overview?view=graph-rest-1.0> | 2024-05-13 | Fetched; default sort and retrieval context reviewed. |
| G4 | searchHit resource type | <https://learn.microsoft.com/en-us/graph/api/resources/searchhit?view=graph-rest-1.0> | 2024-08-09 | Fetched; `rank` definition reviewed. |
| W4 | Use the `retrieve` tool in Work IQ MCP | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/mcp/retrieve> | 2026-11-13 | Fetched; optional score and result contract reviewed. |

Internal references: [API_CAPABILITIES.md](API_CAPABILITIES.md), [EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md), [LICENSING_AND_COST.md](LICENSING_AND_COST.md), [FEASIBILITY_REPORT.md](FEASIBILITY_REPORT.md).

## 2026-12-19 official-docs spot-check (partial refresh)

This supplements the 2026-12-18 map with current official documentation; it is not a full eight-document re-review, independent benchmark, or claim of feature parity. Five official sources were fetched HTTP 200 on 2026-12-19 (Europe/Stockholm); page text was truncated, so observations are limited to visible content. No competitor was installed, run, or compared on a dataset.

| Source (official) | Current visible facts | Integration implication for this project |
|---|---|---|
| [Ragas — List of available metrics](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/) | Navigation/list shows RAG metrics (Context Precision, Context Recall, Context Entities Recall, Noise Sensitivity, Response Relevancy, Faithfulness), NVIDIA metrics (Answer Accuracy, Context Relevance, Response Groundedness), agent/tool metrics, factual-correctness/semantic-similarity/traditional NLP metrics, SQL and general-purpose metrics; also testset-generation docs. | Keep metrics separate: a future optional adapter may import named metric definitions, but do not claim these are calibrated or equivalent to this project's deterministic IR metrics. No Ragas dependency/integration exists here. |
| [DeepEval — Introduction to LLM Evaluation Metrics](https://deepeval.com/docs/metrics-introduction) | Docs header shows Python v4.3.7; page says 50+ ready metrics, almost all predefined metrics use LLM-as-a-judge (JevEval instead uses a system-one model), all output scores 0–1 with a threshold (default 0.5). Navigation additionally exposes local backend storage, synthetic data generation, agent/trajectory and safety categories. | LLM-as-judge score/threshold conventions are not interchangeable with deterministic IR metrics or calibrated probability; optional evaluator import is not planned as a dependency. No integration exists. |
| [Arize Phoenix README (main)](https://github.com/Arize-ai/phoenix/blob/main/README.md) | Open-source tracing/evaluation/experiment platform: spans and sessions, project evaluators on live traces, human annotation/user feedback, datasets/experiments, prompt playground/decisions, pytest/Vitest/Jest CI test integration; OpenTelemetry/OpenInference; self-hosting SQLite/PostgreSQL; ELv2 license; telemetry opt-out. | Observability/tracing bridge is a possible future integration, not present. This project currently has no OpenTelemetry exporter, trace server, prompt playground or ELv2 dependency. |
| [LangSmith — Evaluation concepts](https://docs.langchain.com/langsmith/evaluation-concepts) | Frames offline evaluation on datasets/examples/experiments vs online evaluation on runs/threads; evaluators can be human, code, LLM-as-judge, decision model or pairwise; recommends curated examples and distinguishes evaluation from testing. | Useful evaluator taxonomy: this project remains offline/local and deterministic-first. No LangSmith API integration or online-traffic monitoring exists; don't claim online evaluation. |
| [Microsoft Foundry — Observability in generative AI](https://learn.microsoft.com/en-us/azure/ai-foundry/concepts/observability) | Last updated 2026-10-17. Built-in general quality metrics (coherence, fluency), RAG-specific groundedness/relevance, safety/security and agent metrics; custom evaluators; OpenTelemetry tracing; production monitoring, continuous/sampled and scheduled evaluation, alerts, red teaming. | Confirms Microsoft's broader cloud evaluation surface; it is not a Microsoft 365 retrieval benchmark. This project has no Foundry evaluator/SDK integration or cloud trace export and cannot claim parity with its managed safety/agent evaluation suite. |

**Unchanged positioning after spot-check:** the defensible level of comparison is scoped local evidence—this project's differentiators remain provider-independent deterministic IR evaluation over shared judgments, explicit provider comparability/limits, local-first storage, reproducible reports and CLI/API parity. Broader judge/observability/agent workflows remain competitor strengths. **Refresh status:** Partial—five official pages rechecked (2026-12-19; content truncation noted); remaining Phase 0 research docs and the full integration map are not re-reviewed. The README main branch was fetched without pinning a commit, so its snapshot is not content-addressed.

**Fetch record:** Ragas page HTTP 200; DeepEval page HTTP 200 (docs header shows Python v4.3.7); Arize docs root HTTP 200 but body truncated, followed by main README HTTP 200; LangSmith page HTTP 200; Microsoft Learn page HTTP 200, last-updated field 2026-10-17; all accessed 2026-12-19 Europe/Stockholm. No claim is made beyond visible text; search results were not used as evidence.
