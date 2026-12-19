"""Local reference retrievers: BM25, hashed-vector baseline, hybrid RRF, lexical rerank.

These are dependency-free baselines intended for local evaluation and tests.
The hashing vector model is a deterministic feature baseline, not a semantic
embedding model. An optional Sentence Transformers adapter is available when
the [embeddings] extra is installed.
"""

from __future__ import annotations

import hashlib
import math
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from ..errors import ConfigError, ProviderError
from ..models import (
    CostObservation,
    DatasetBundle,
    Document,
    ProviderCapabilities,
    ProviderConfig,
    Query,
    RetrievalResponse,
    RetrievedHit,
    UsageObservation,
)
from .base import Provider
from .filters import matches_local_filters, validate_local_filters

TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)


def tokenize(text: str) -> list[str]:
    """Unicode-aware lowercase tokenization with CJK unigram expansion."""

    normalized = unicodedata.normalize("NFKC", text).casefold()
    tokens: list[str] = []
    for match in TOKEN_RE.finditer(normalized):
        value = match.group(0)
        if any("\u3400" <= char <= "\u9fff" or "\u3040" <= char <= "\u30ff" or "\uac00" <= char <= "\ud7af" for char in value):
            tokens.extend(value)
            if len(value) > 1:
                tokens.extend(value[index : index + 2] for index in range(len(value) - 1))
        else:
            tokens.append(value)
    return tokens


class Embedder(Protocol):
    model_id: str

    def encode(self, texts: Sequence[str]) -> list[list[float]]: ...


class HashingEmbedder:
    """Stable signed feature-hashing vector baseline (lexical, not semantic)."""

    model_id = "hashing-v1"

    def __init__(self, dimensions: int = 512) -> None:
        if dimensions < 32 or dimensions > 8192:
            raise ConfigError("embedding_dimensions must be between 32 and 8192")
        self.dimensions = dimensions

    @staticmethod
    def _features(text: str) -> list[str]:
        tokens = tokenize(text)
        features = list(tokens)
        features.extend(f"{left} {right}" for left, right in zip(tokens, tokens[1:], strict=False))
        for token in tokens:
            if len(token) >= 5:
                features.extend(f"#{token[i:i+3]}" for i in range(len(token) - 2))
        return features

    def encode(self, texts: Sequence[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            vector = [0.0] * self.dimensions
            for feature in self._features(text):
                digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
                number = int.from_bytes(digest, "little")
                index = number % self.dimensions
                sign = 1.0 if (number >> 63) & 1 else -1.0
                vector[index] += sign
            norm = math.sqrt(sum(value * value for value in vector))
            if norm > 0:
                vector = [value / norm for value in vector]
            vectors.append(vector)
        return vectors


class SentenceTransformerEmbedder:
    """Optional real embedding model adapter; imported lazily."""

    def __init__(
        self,
        model_name: str,
        *,
        model_path: str | None = None,
        expected_sha256: str | None = None,
    ) -> None:
        if expected_sha256 is not None and model_path is None:
            raise ProviderError(
                "embedding_model_sha256 requires embedding_model_path for local offline weight pinning.",
                code="EMBEDDING_CONFIG_INVALID",
            )
        target = model_name
        self.model_digest: str | None = None
        local_only = False
        if model_path is not None:
            directory = Path(model_path).expanduser().resolve()
            if not directory.is_dir():
                raise ProviderError(
                    f"Local embedding_model_path is not a directory: {directory}",
                    code="EMBEDDING_MODEL_UNAVAILABLE",
                )
            digest = hashlib.sha256()
            for file_path in sorted(directory.rglob("*")):
                if file_path.is_dir():
                    continue
                if file_path.is_symlink():
                    raise ProviderError(
                        "Local embedding model directory must not contain symlinks.",
                        code="EMBEDDING_MODEL_INVALID",
                    )
                relative = file_path.relative_to(directory).as_posix()
                if relative == "model_digest.sha256":
                    continue
                digest.update(relative.encode("utf-8") + b"\0")
                digest.update(hashlib.sha256(file_path.read_bytes()).digest())
            actual = digest.hexdigest()
            self.model_digest = actual
            if expected_sha256 is not None and expected_sha256 != actual:
                raise ProviderError(
                    f"Local embedding model digest mismatch: expected {expected_sha256}, observed {actual}.",
                    code="EMBEDDING_DIGEST_MISMATCH",
                )
            target = str(directory)
            local_only = True
        try:
            from sentence_transformers import SentenceTransformer  # type: ignore[import-not-found]
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise ProviderError(
                "The sentence-transformers embedding adapter requires the optional dependency: "
                "install 'copilot-rag-benchmark[embeddings]'.",
                code="EMBEDDING_DEPENDENCY_MISSING",
            ) from exc
        self.model_id = f"sentence-transformers:{model_name}"
        try:
            self._model = SentenceTransformer(target, local_files_only=local_only)
        except Exception as exc:  # pragma: no cover - model download/load failure
            raise ProviderError(
                f"Could not load the configured local embedding model '{model_name}': {type(exc).__name__}",
                code="EMBEDDING_MODEL_UNAVAILABLE",
            ) from exc

    def encode(self, texts: Sequence[str]) -> list[list[float]]:
        vectors = self._model.encode(list(texts), normalize_embeddings=True, show_progress_bar=False)
        return [[float(value) for value in vector] for vector in vectors]


def _dot(left: Sequence[float], right: Sequence[float]) -> float:
    if len(left) != len(right):
        raise ProviderError("Embedding dimension mismatch within one index", code="EMBEDDING_DIMENSION_MISMATCH")
    return sum(a * b for a, b in zip(left, right, strict=True))


@dataclass
class _Candidate:
    document: Document
    score: float
    score_kind: str


class LocalRetrievalProvider(Provider):
    def __init__(
        self,
        config: ProviderConfig,
        capabilities: ProviderCapabilities,
        bundle: DatasetBundle,
        *,
        retriever: str,
    ) -> None:
        super().__init__(config, capabilities)
        self.retriever = retriever
        settings = config.settings
        self.k1 = float(settings.get("bm25_k1", 1.5))
        self.b = float(settings.get("bm25_b", 0.75))
        if not 0.0 <= self.b <= 1.0 or self.k1 <= 0:
            raise ConfigError("bm25_k1 must be > 0 and bm25_b must be between 0 and 1")
        self.rrf_k = int(settings.get("rrf_k", 60))
        if self.rrf_k < 1:
            raise ConfigError("rrf_k must be >= 1")
        self.rerank_candidates = int(settings.get("rerank_candidates", 30))
        if self.rerank_candidates < 1:
            raise ConfigError("rerank_candidates must be >= 1")
        self.lexical_weight = float(settings.get("rerank_weight", 0.35))
        if not 0.0 <= self.lexical_weight <= 1.0:
            raise ConfigError("rerank_weight must be between 0 and 1")

        self.documents = list(bundle.documents)
        self.by_id = {document.id: document for document in self.documents}
        self.term_counts: dict[str, Counter[str]] = {}
        self.lengths: dict[str, int] = {}
        self.document_frequency: Counter[str] = Counter()
        for document in self.documents:
            tokens = tokenize(f"{document.title} {document.title} {document.text}")
            counts = Counter(tokens)
            self.term_counts[document.id] = counts
            self.lengths[document.id] = len(tokens)
            self.document_frequency.update(counts.keys())
        self.total_documents = max(1, len(self.documents))
        self.average_length = sum(self.lengths.values()) / self.total_documents if self.documents else 1.0
        if self.average_length <= 0:
            self.average_length = 1.0

        self.embedder: Embedder | None = None
        self.embeddings: dict[str, list[float]] = {}
        if retriever in {"vector", "hybrid", "hybrid-rerank"}:
            model = settings.get("embedding_model", "hashing")
            if model == "hashing":
                self.embedder = HashingEmbedder(int(settings.get("embedding_dimensions", 512)))
            elif model == "sentence-transformers":
                self.embedder = SentenceTransformerEmbedder(
                    str(settings.get("embedding_model_name", "sentence-transformers/all-MiniLM-L6-v2")),
                    model_path=settings.get("embedding_model_path"),
                    expected_sha256=settings.get("embedding_model_sha256"),
                )
            else:
                raise ConfigError(
                    "embedding_model must be 'hashing' or 'sentence-transformers' for the local retriever"
                )
            texts = [f"{document.title}\n{document.text}" for document in self.documents]
            vectors = self.embedder.encode(texts) if texts else []
            self.embeddings = {document.id: vector for document, vector in zip(self.documents, vectors, strict=True)}

    def _visible_documents(self, query: Query) -> list[Document]:
        validate_local_filters(query.filters)
        visible: list[Document] = []
        for document in self.documents:
            if query.access_context is not None and document.allowed_principals is not None:
                principals = {query.access_context.principal, *query.access_context.groups}
                if not principals.intersection(document.allowed_principals):
                    continue
            try:
                if not matches_local_filters(document.metadata, query.filters):
                    continue
            except Exception:
                continue
            visible.append(document)
        return visible

    def validate_filters(self, filters: dict[str, Any]) -> None:
        validate_local_filters(filters)

    def _bm25_score(self, query_tokens: Counter[str], document_id: str) -> float:
        counts = self.term_counts[document_id]
        length = self.lengths[document_id]
        score = 0.0
        for token, query_frequency in query_tokens.items():
            tf = counts.get(token, 0)
            if tf == 0:
                continue
            df = self.document_frequency.get(token, 0)
            idf = math.log(1.0 + (self.total_documents - df + 0.5) / (df + 0.5))
            denominator = tf + self.k1 * (1.0 - self.b + self.b * length / self.average_length)
            score += idf * (tf * (self.k1 + 1.0) / denominator) * (1.0 + math.log(query_frequency))
        return score

    def _bm25_ranking(self, query_tokens: Counter[str], documents: Iterable[Document]) -> list[_Candidate]:
        candidates: list[_Candidate] = []
        for document in documents:
            score = self._bm25_score(query_tokens, document.id)
            if score > 0.0:
                candidates.append(_Candidate(document, score, "bm25_lexical"))
        candidates.sort(key=lambda item: (-item.score, item.document.id))
        return candidates

    def _vector_ranking(self, query: Query, documents: Iterable[Document]) -> list[_Candidate]:
        if self.embedder is None:
            return []
        query_vector = self.embedder.encode([f"{query.text}"])[0]
        candidates: list[_Candidate] = []
        for document in documents:
            score = _dot(query_vector, self.embeddings[document.id])
            if score > 0.0:
                candidates.append(_Candidate(document, score, "hashing_cosine" if isinstance(self.embedder, HashingEmbedder) else "embedding_cosine"))
        candidates.sort(key=lambda item: (-item.score, item.document.id))
        return candidates

    def _hybrid_ranking(self, query: Query, documents: list[Document], *, count: int) -> list[_Candidate]:
        query_tokens = Counter(tokenize(query.text))
        bm25 = self._bm25_ranking(query_tokens, documents)
        vector = self._vector_ranking(query, documents)
        fused_scores: dict[str, float] = {}
        docs = {document.id: document for document in documents}
        for ranking in (bm25, vector):
            for rank, candidate in enumerate(ranking, start=1):
                fused_scores[candidate.document.id] = fused_scores.get(candidate.document.id, 0.0) + 1.0 / (
                    self.rrf_k + rank
                )
        order = {document.id: index for index, document in enumerate(documents)}
        ranked_ids = sorted(fused_scores, key=lambda doc_id: (-fused_scores[doc_id], order[doc_id]))
        return [_Candidate(docs[doc_id], fused_scores[doc_id], "rrf_hybrid") for doc_id in ranked_ids[:count]]

    def _lexical_rerank(self, query: Query, candidates: list[_Candidate]) -> list[_Candidate]:
        query_tokens = tokenize(query.text)
        query_set = set(query_tokens)
        if not query_set:
            return candidates
        reranked: list[_Candidate] = []
        for candidate in candidates:
            title_tokens = set(tokenize(candidate.document.title))
            document_tokens = set(tokenize(candidate.document.text))
            title_coverage = len(query_set & title_tokens) / len(query_set)
            document_coverage = len(query_set & document_tokens) / len(query_set)
            phrase = 1.0 if query.text.casefold().strip() in candidate.document.title.casefold() else 0.0
            lexical = 0.5 * title_coverage + 0.35 * document_coverage + 0.15 * phrase
            blended = (1.0 - self.lexical_weight) * candidate.score + self.lexical_weight * lexical * max(
                abs(candidate.score), 0.001
            )
            reranked.append(_Candidate(candidate.document, blended, "hybrid_rrf_plus_lexical_rerank"))
        reranked.sort(key=lambda item: (-item.score, item.document.id))
        return reranked

    def execute(self, query: Query, *, limit: int, timeout_seconds: float) -> RetrievalResponse:
        documents = self._visible_documents(query)
        diagnostics: dict[str, Any] = {
            "retriever": self.retriever,
            "corpus_documents": len(self.documents),
            "visible_documents": len(documents),
            "filter_count": len(query.filters),
            "execution_mode": "local",
        }
        if self.retriever == "bm25":
            ranking = self._bm25_ranking(Counter(tokenize(query.text)), documents)
            representative_kind = "bm25_lexical"
        elif self.retriever == "vector":
            ranking = self._vector_ranking(query, documents)
            representative_kind = "hashing_cosine" if isinstance(self.embedder, HashingEmbedder) else "embedding_cosine"
        elif self.retriever == "hybrid":
            ranking = self._hybrid_ranking(query, documents, count=limit)
            representative_kind = "rrf_hybrid"
        elif self.retriever == "hybrid-rerank":
            pool = max(limit, self.rerank_candidates)
            preliminary = self._hybrid_ranking(query, documents, count=pool)
            ranking = self._lexical_rerank(query, preliminary)[:limit]
            representative_kind = "hybrid_rrf_plus_lexical_rerank"
        else:
            raise ConfigError(f"Unknown local retriever: {self.retriever}")

        hits: list[RetrievedHit] = []
        for rank, candidate in enumerate(ranking[:limit], start=1):
            document = candidate.document
            hits.append(
                RetrievedHit(
                    rank=rank,
                    document_id=document.id,
                    title=document.title,
                    text=document.text,
                    source_url=document.uri,
                    score=round(float(candidate.score), 8),
                    score_kind=candidate.score_kind,
                    metadata={"document": document.metadata, "language": document.language},
                    native_ids={"corpus_id": document.id},
                )
            )
        return RetrievalResponse(
            provider_id=self.config.id,
            query_id=query.id,
            hits=hits,
            ranking_policy="provider_order",
            score_semantics=representative_kind,
            source_unit="document",
            raw_response=None,
            usage=UsageObservation(api_calls=0),
            cost=CostObservation(amount=0.0, basis="not_billed", note="Local in-process reference retriever"),
            diagnostics=diagnostics,
        )


def local_capabilities(
    *,
    provider_id: str,
    retriever: str,
    display_name: str,
) -> ProviderCapabilities:
    descriptions = {
        "bm25": "Dependency-free BM25 lexical baseline over the benchmark corpus.",
        "vector": "Deterministic hashed-vector baseline; lexical feature similarity, not a semantic embedding model.",
        "hybrid": "Reciprocal-rank fusion of BM25 and the configured local vector baseline.",
        "hybrid-rerank": "Hybrid RRF followed by a deterministic lexical title/content reranker.",
    }
    return ProviderCapabilities(
        provider_id=provider_id,
        display_name=display_name,
        family="custom-rag",
        description=descriptions[retriever],
        document_retrieval=True,
        passage_retrieval=False,
        metadata_filters=True,
        filter_description="Equality, membership, prefix, contains, and numeric/date comparisons over document metadata.",
        pagination=False,
        relevance_scores=True,
        score_semantics={
            "bm25": "BM25 lexical score (provider-local, not comparable across providers).",
            "vector": "Cosine similarity in the configured local feature space.",
            "hybrid": "Reciprocal Rank Fusion score (k=60 by default).",
            "hybrid-rerank": "Blended RRF and deterministic lexical rerank score.",
        }[retriever],
        citations=True,
        permission_trimming="local",
        cost_metadata=True,
        freshness_metadata=True,
        max_top_k=None,
        result_unit="document",
        ranking_policy="provider_order",
        auth_requirements="None — local in-process reference.",
        licensing="Project MIT code; optional embedding model weights carry their own licenses.",
        maturity="reference",
        live_verified=True,
        notes=[
            "Builds its index from the same benchmark corpus for every provider, so corpus comparability is explicit.",
            "Security trimming is applied against query.access_context; unrestricted queries bypass document ACLs by design.",
        ],
    )
