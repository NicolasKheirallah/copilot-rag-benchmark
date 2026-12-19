"""Provider extension contract."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from ..errors import ProviderInputError, UnsupportedCapabilityError
from ..models import ProviderCapabilities, ProviderConfig, Query, RetrievalResponse


class Provider(ABC):
    """One configured retriever.

    A provider owns transport/normalization details and returns canonical hits.
    The benchmark runner owns timing, retries, checkpoints, evaluation, and
    cost aggregation. Provider score numbers are never compared across
    providers; judgments and ranks drive metrics.
    """

    def __init__(self, config: ProviderConfig, capabilities: ProviderCapabilities) -> None:
        self.config = config
        self.capabilities = capabilities

    def validate_request(self, query: Query, limit: int) -> None:
        if limit < 1:
            raise ProviderInputError("limit must be at least 1")
        if self.capabilities.max_top_k is not None and limit > self.capabilities.max_top_k:
            raise ProviderInputError(
                f"{self.config.provider} supports at most top-{self.capabilities.max_top_k}; "
                f"requested top-{limit}.",
                code="RESULT_LIMIT_UNSUPPORTED",
            )
        self.validate_filters(query.filters)

    def validate_filters(self, filters: dict[str, Any]) -> None:
        """Fail closed if a provider cannot honor this query's filter contract."""

        if filters and not self.capabilities.metadata_filters:
            raise UnsupportedCapabilityError(
                f"{self.config.provider} does not implement the benchmark's metadata-filter contract. "
                "Refusing to silently ignore query filters.",
                code="UNSUPPORTED_FILTERS",
            )

    def validate_query_filters(self, query: Query) -> None:
        """Validate a query's filters, including provider-specific query-text constraints.

        Most providers only need the canonical filter object; providers that
        embed filters in free text can override this hook so preflight sees the
        complete request shape rather than discovering the problem per item.
        """

        self.validate_filters(query.filters)

    def query(self, query: Query, *, limit: int, timeout_seconds: float) -> RetrievalResponse:
        self.validate_request(query, limit)
        response = self.execute(query, limit=limit, timeout_seconds=timeout_seconds)
        if response.provider_id != self.config.id:
            raise ProviderInputError("Provider returned a response for a different provider id")
        if response.query_id != query.id:
            raise ProviderInputError("Provider returned a response for a different query id")
        return response

    def close(self) -> None:
        """Release provider-owned resources; default providers hold none."""
        return None

    @abstractmethod
    def execute(self, query: Query, *, limit: int, timeout_seconds: float) -> RetrievalResponse:
        raise NotImplementedError

    def describe(self) -> dict[str, Any]:
        return {
            "id": self.config.id,
            "provider": self.config.provider,
            "name": self.config.name,
            "execution_mode": self.config.execution_mode,
            "capabilities": self.capabilities.model_dump(mode="json"),
        }
