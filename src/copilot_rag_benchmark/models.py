"""Versioned data contracts.

The models intentionally use explicit identifiers and preserve provider-native
details instead of flattening them away. Contract changes require a
SCHEMA_VERSION bump and a migration note.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SCHEMA_VERSION = "1.0"
# Grounded-answer artifacts/evaluations form their own versioned contract
# family; adding them does not alter the existing run/dataset schema 1.0 data.
ANSWER_SCHEMA_VERSION = "1.0"


def utcnow() -> datetime:
    return datetime.now(UTC)


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class AccessContext(Contract):
    principal: str = Field(min_length=1, max_length=256)
    groups: list[str] = Field(default_factory=list)


class Document(Contract):
    id: str = Field(min_length=1, max_length=256)
    title: str = ""
    text: str = Field(min_length=1)
    language: str = Field(default="en", min_length=2, max_length=20)
    uri: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    identifiers: dict[str, str] = Field(default_factory=dict)
    # None = no document-level ACL in the benchmark corpus. An empty list means
    # explicitly no principal may retrieve the document.
    allowed_principals: list[str] | None = None


class SupportingEvidence(Contract):
    document_id: str | None = None
    passage: str = ""


class Query(Contract):
    id: str = Field(min_length=1, max_length=256)
    text: str = Field(min_length=1)
    language: str = Field(default="en", min_length=2, max_length=20)
    category: str = Field(default="uncategorized", max_length=80)
    difficulty: Literal["easy", "medium", "hard", "unspecified"] = "unspecified"
    expected_answer: str | None = None
    # Optional human/rubric-written facts used for deterministic lexical coverage.
    required_facts: list[str] = Field(default_factory=list, max_length=100)
    supporting_evidence: list[SupportingEvidence] = Field(default_factory=list)
    filters: dict[str, Any] = Field(default_factory=dict)
    access_context: AccessContext | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("required_facts")
    @classmethod
    def validate_required_facts(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        seen: set[str] = set()
        for fact in value:
            text = " ".join(fact.split())
            if not text or len(text) > 500 or not any(character.isalnum() for character in text):
                raise ValueError("required_facts entries must be non-empty readable text of at most 500 characters")
            key = text.casefold()
            if key in seen:
                raise ValueError("required_facts must not contain duplicate facts after whitespace/case normalization")
            seen.add(key)
            cleaned.append(text)
        return cleaned


class RelevanceJudgment(Contract):
    query_id: str = Field(min_length=1, max_length=256)
    document_id: str = Field(min_length=1, max_length=256)
    grade: int = Field(ge=0, le=100)
    rationale: str | None = None


class DatasetDatasheet(Contract):
    """Structured dataset provenance/consent metadata stored under metadata.datasheet."""

    collection: str = Field(min_length=1, max_length=4000)
    consent: str = Field(min_length=1, max_length=4000)
    annotation_protocol: str = Field(min_length=1, max_length=4000)
    limitations: list[str] = Field(min_length=1, max_length=100)
    license: str | None = Field(default=None, max_length=200)


class DatasetManifest(Contract):
    schema_version: str = SCHEMA_VERSION
    id: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    version: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9][A-Za-z0-9._+-]*$")
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    synthetic: bool = False
    license: str = "unspecified"
    created_at: datetime = Field(default_factory=utcnow)
    corpus_version: str = "1"
    languages: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    source: str | None = None
    content_sha256: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @property
    def datasheet(self) -> DatasetDatasheet | None:
        raw = self.metadata.get("datasheet")
        return None if raw is None else DatasetDatasheet.model_validate(raw)

    @model_validator(mode="after")
    def validate_optional_datasheet(self) -> DatasetManifest:
        datasheet = self.datasheet
        if datasheet is not None and datasheet.license is not None and datasheet.license != self.license:
            raise ValueError("metadata.datasheet.license must match manifest license when supplied")
        return self

    @field_validator("schema_version")
    @classmethod
    def supported_schema_version(cls, value: str) -> str:
        if value != SCHEMA_VERSION:
            raise ValueError(
                f"unsupported dataset manifest schema version: {value!r}; expected {SCHEMA_VERSION!r}"
            )
        return value


class DatasetBundle(Contract):
    manifest: DatasetManifest
    documents: list[Document]
    queries: list[Query]
    judgments: list[RelevanceJudgment]


class AnnotationReview(Contract):
    """Append-only human decision over one generated query or relevance judgment."""

    id: str
    dataset_id: str
    dataset_version: str
    dataset_sha256: str
    target_type: Literal["query", "judgment"]
    query_id: str
    document_id: str | None = None
    target_sha256: str
    action: Literal["accept", "edit", "reject"]
    reviewer: str = Field(min_length=1, max_length=128)
    note: str = Field(default="", max_length=4000)
    before: dict[str, Any]
    after: dict[str, Any] | None = None
    created_at: datetime = Field(default_factory=utcnow)


class JudgeOverride(Contract):
    """Append-only human annotation over one query estimate in a stored judge evaluation."""

    id: str
    judge_evaluation_id: str
    run_id: str
    query_id: str
    reviewer: str = Field(min_length=1, max_length=128)
    decision: Literal["confirm", "override"]
    faithfulness: float | None = Field(default=None, ge=0.0, le=1.0)
    answer_relevance: float | None = Field(default=None, ge=0.0, le=1.0)
    rationale: str = Field(min_length=1, max_length=4000)
    original_snapshot: dict[str, Any]
    created_at: datetime = Field(default_factory=utcnow)


class ProviderCapabilities(Contract):
    provider_id: str
    display_name: str
    family: Literal["custom-rag", "microsoft-365", "fixture"]
    description: str
    document_retrieval: bool = True
    passage_retrieval: bool = False
    metadata_filters: bool = False
    filter_description: str = ""
    pagination: bool = False
    relevance_scores: bool = False
    score_semantics: str = "none"
    citations: bool = False
    permission_trimming: Literal["provider", "local", "none", "unverified"] = "unverified"
    cost_metadata: bool = False
    freshness_metadata: bool = False
    streaming: bool = False
    max_top_k: int | None = None
    result_unit: Literal["document", "passage"] = "document"
    ranking_policy: Literal["provider_order", "score_desc_derived", "unranked"] = "provider_order"
    auth_requirements: str
    licensing: str
    maturity: Literal["ga", "preview", "reference", "fixture", "unverified"]
    live_verified: bool = False
    notes: list[str] = Field(default_factory=list)


class ProviderConfig(Contract):
    """Non-secret provider configuration. Credentials are resolved at runtime."""

    id: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    provider: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=160)
    settings: dict[str, Any] = Field(default_factory=dict)
    corpus_binding: str | None = None
    indexing_status: Literal["complete", "partial", "unknown"] = "unknown"
    index_freshness: str | None = None
    # Caller-declared immutable index snapshot identity. This is a provenance
    # declaration, not a cryptographic attestation of remote content.
    index_snapshot_id: str | None = Field(default=None, min_length=1, max_length=256)
    index_snapshot_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    index_snapshot_signature: str | None = Field(
        default=None, pattern=r"^hmac-sha256:[0-9a-f]{64}$"
    )
    execution_mode: Literal["live", "fixture", "local"] = "local"
    notes: str | None = None

    @model_validator(mode="after")
    def validate_index_snapshot_pair(self) -> ProviderConfig:
        if (self.index_snapshot_id is None) != (self.index_snapshot_sha256 is None):
            raise ValueError(
                "index_snapshot_id and index_snapshot_sha256 must be supplied together"
            )
        if self.index_snapshot_id is not None and not self.index_snapshot_id.strip():
            raise ValueError("index_snapshot_id must not be blank")
        if self.index_snapshot_signature is not None and self.index_snapshot_id is None:
            raise ValueError(
                "index_snapshot_signature requires index_snapshot_id and index_snapshot_sha256"
            )
        return self


class UsageObservation(Contract):
    """Observed provider usage. None means not observed; zero is a measurement."""

    api_calls: int | None = Field(default=None, ge=0)
    copilot_credits: float | None = Field(default=None, ge=0)
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    embedding_tokens: int | None = Field(default=None, ge=0)
    other: dict[str, float] = Field(default_factory=dict)


class CostObservation(Contract):
    amount: float | None = Field(default=None, ge=0)
    currency: str = "USD"
    basis: Literal["measured", "estimated", "not_billed", "unknown"] = "unknown"
    note: str = ""
    pricing_source: str | None = None


class RetrievedHit(Contract):
    rank: int = Field(ge=1)
    document_id: str | None = None
    passage_id: str | None = None
    title: str = ""
    text: str = ""
    source_url: str | None = None
    score: float | None = None
    score_kind: str = "none"
    metadata: dict[str, Any] = Field(default_factory=dict)
    native_ids: dict[str, str] = Field(default_factory=dict)


class RetrievalResponse(Contract):
    provider_id: str
    query_id: str
    hits: list[RetrievedHit] = Field(default_factory=list)
    ranking_policy: Literal["provider_order", "score_desc_derived", "unranked"] = "provider_order"
    score_semantics: str = "none"
    source_unit: Literal["document", "passage"] = "document"
    latency_ms: float | None = Field(default=None, ge=0)
    retrieved_at: datetime = Field(default_factory=utcnow)
    raw_response: dict[str, Any] | None = None
    usage: UsageObservation = Field(default_factory=UsageObservation)
    cost: CostObservation = Field(default_factory=CostObservation)
    diagnostics: dict[str, Any] = Field(default_factory=dict)
    request_id: str | None = None
    retry_count: int = Field(default=0, ge=0)
    throttled_count: int = Field(default=0, ge=0)


class ErrorRecord(Contract):
    code: str
    message: str
    error_class: str
    retryable: bool = False
    http_status: int | None = None


class QueryEvaluation(Contract):
    query_id: str
    provider_id: str
    status: Literal["completed", "failed"]
    metrics: dict[str, float | None] = Field(default_factory=dict)
    relevant_count: int = 0
    retrieved_count: int = 0
    unique_count: int = 0
    mapped_count: int = 0
    duplicate_count: int = 0
    missing_source_count: int = 0
    unjudged_count: int = 0
    # Number of documents with grade > 0 for this query (the eligibility set
    # for graded nDCG). None marks an older checkpoint row without this field;
    # failure-penalized aggregation then falls back to thresholded relevant_count.
    graded_count: int | None = None
    # De-duplicated top-K mapped document ids (None = an unmapped hit) and the
    # judged relevant document ids for this query. These make run-level
    # coverage, overlap, and paired comparisons reproducible from persisted
    # evaluations instead of re-querying a provider.
    retrieved_ids: list[str | None] = Field(default_factory=list)
    relevant_ids: list[str] = Field(default_factory=list)
    latency_ms: float | None = None
    # Retry/throttle observations remain diagnostics rather than metrics;
    # additive defaults keep previously checkpointed evaluations readable.
    retry_count: int = Field(default=0, ge=0)
    throttled_count: int = Field(default=0, ge=0)
    error: ErrorRecord | None = None
    # Ranking capability observed/configured for this evaluation. Failed calls
    # carry the provider's declared capability so unranked failures can never
    # receive artificial rank-sensitive penalties. None keeps older checkpoint
    # rows readable with their historical penalty behavior.
    rank_sensitive_allowed: bool | None = None


class AnswerCitation(Contract):
    """A citation to one piece of the provider's in-context top-K evidence.

    ``hit_rank`` is the 1-based position in the retrieved evidence list that
    was actually passed to the answer producer for this run/provider/query.
    It is not a global document id. ``quote`` is an optional verbatim excerpt
    supplied by the answer producer; the deterministic evaluator only checks
    normalized token containment, never semantic entailment.
    """

    hit_rank: int = Field(ge=1)
    quote: str | None = Field(default=None, max_length=2000)


class AnswerClaim(Contract):
    id: str = Field(min_length=1, max_length=128)
    text: str = Field(min_length=1, max_length=20_000)
    citations: list[AnswerCitation] = Field(default_factory=list)

    @field_validator("citations")
    @classmethod
    def unique_cited_ranks(cls, value: list[AnswerCitation]) -> list[AnswerCitation]:
        ranks = [citation.hit_rank for citation in value]
        if len(ranks) != len(set(ranks)):
            raise ValueError("citation hit ranks must be unique within a claim")
        return value


class AnswerArtifact(Contract):
    """Imported answer claims/citations for one query under one provider.

    The engine does not generate or semantically grade answers in this
    contract family. A producer supplies the answer, claims, and citations;
    deterministic evaluation measures their structural relationship to the
    recorded retrieval context and reference-answer token overlap only.
    """

    query_id: str = Field(min_length=1, max_length=256)
    status: Literal["answered", "abstained"] = "answered"
    answer_text: str = Field(default="", max_length=200_000)
    claims: list[AnswerClaim] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_answer_artifact(self) -> AnswerArtifact:
        if self.status == "answered" and not self.answer_text.strip():
            raise ValueError("answered artifacts require non-empty answer_text")
        claim_ids = [claim.id for claim in self.claims]
        if len(claim_ids) != len(set(claim_ids)):
            raise ValueError("claim ids must be unique within an answer artifact")
        return self


class AnswerArtifactDocument(Contract):
    schema_version: str = ANSWER_SCHEMA_VERSION
    producer: dict[str, Any] = Field(default_factory=dict)
    answers: list[AnswerArtifact] = Field(default_factory=list)

    @field_validator("schema_version")
    @classmethod
    def supported_schema_version(cls, value: str) -> str:
        if value != ANSWER_SCHEMA_VERSION:
            raise ValueError(f"unsupported answer artifact schema version: {value!r}")
        return value

    @model_validator(mode="after")
    def unique_answer_queries(self) -> AnswerArtifactDocument:
        query_ids = [artifact.query_id for artifact in self.answers]
        if len(query_ids) != len(set(query_ids)):
            raise ValueError("answers must contain at most one artifact per query_id")
        return self


class RunConfig(Contract):
    @model_validator(mode="before")
    @classmethod
    def drop_removed_metrics_knob(cls, data: Any) -> Any:
        """Accept legacy persisted configs that still contain the removed no-op field."""
        if isinstance(data, dict) and "metrics" in data:
            data = {key: value for key, value in data.items() if key != "metrics"}
        return data

    name: str = Field(min_length=1, max_length=180)
    dataset_id: str
    dataset_version: str
    dataset_sha256: str
    dataset_manifest_sha256: str | None = None
    metric_version: str | None = None
    providers: list[ProviderConfig] = Field(min_length=1)
    k: int = Field(default=10, ge=1, le=1000)
    query_ids: list[str] | None = None
    relevance_threshold: int = Field(default=1, ge=1)
    unjudged_relevance: int = Field(default=0, ge=0)
    concurrency: int = Field(default=2, ge=1, le=32)
    max_retries: int = Field(default=2, ge=0, le=10)
    backoff_seconds: float = Field(default=0.5, ge=0, le=60)
    timeout_seconds: float = Field(default=30.0, gt=0, le=600)
    seed: int = 20260717
    bootstrap_samples: int = Field(default=1000, ge=0, le=20000)
    store_raw_responses: bool = True
    notes: str | None = None

    @field_validator("providers")
    @classmethod
    def unique_provider_ids(cls, value: list[ProviderConfig]) -> list[ProviderConfig]:
        ids = [item.id for item in value]
        if len(ids) != len(set(ids)):
            raise ValueError("provider ids must be unique within a benchmark run")
        return value

    @field_validator("unjudged_relevance")
    @classmethod
    def unjudged_cannot_count_as_relevant(cls, value: int) -> int:
        if value != 0:
            raise ValueError(
                "unjudged documents are treated as non-relevant; positive unjudged_relevance is not supported"
            )
        return value


class EnvironmentSnapshot(Contract):
    app_version: str
    python_version: str
    platform: str
    machine: str
    os_release: str
    git_commit: str | None = None
    captured_at: datetime = Field(default_factory=utcnow)
    seed: int
    timezone: str | None = None


class BenchmarkRunRecord(Contract):
    id: str
    config: RunConfig
    status: Literal["pending", "running", "paused", "cancelling", "cancelled", "completed", "completed_with_errors", "failed"]
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    updated_at: datetime
    environment: EnvironmentSnapshot
    notes: str | None = None
