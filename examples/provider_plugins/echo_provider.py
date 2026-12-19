"""Minimal working external-provider example for the plugin API.

Enable explicitly from a repository checkout:

    PYTHONPATH=. COPILOT_RAG_PROVIDER_PLUGINS=examples.provider_plugins.echo_provider \
        uv run copilot-rag-benchmark providers list

This example is outside the installed package, so the repository root must be
importable via ``PYTHONPATH``. This provider is a deterministic test-only echo:
it returns the corpus's first document for every query, so its metrics are not
evidence of retrieval quality. Copy this shape into your own package, replace
the ``execute`` body with your RAG system's retrieval call, and report accurate
capabilities and limitations.
"""

from __future__ import annotations

from typing import Any

from copilot_rag_benchmark.models import (
    DatasetBundle,
    ProviderCapabilities,
    ProviderConfig,
    Query,
    RetrievalResponse,
    RetrievedHit,
)
from copilot_rag_benchmark.providers import Provider, register_provider

PLUGIN_KEY = "example-echo"


def _capabilities(provider_id: str, execution_mode: str) -> ProviderCapabilities:
    if execution_mode != "local":
        raise ValueError("The example echo provider only supports local execution.")
    return ProviderCapabilities(
        provider_id=provider_id,
        display_name="Example echo (test-only)",
        family="custom-rag",
        description="First-document echo used to demonstrate external provider registration.",
        metadata_filters=False,
        max_top_k=None,
        auth_requirements="none",
        licensing="Local example only; not a vendor adapter.",
        maturity="reference",
        live_verified=False,
        notes=["Test-only: returns bundle.documents[0] for every query; do not use for quality claims."],
    )


class ExampleEchoProvider(Provider):
    def __init__(self, config: ProviderConfig, capabilities: ProviderCapabilities, document_id: str) -> None:
        super().__init__(config, capabilities)
        self.document_id = document_id

    def execute(self, query: Query, *, limit: int, timeout_seconds: float) -> RetrievalResponse:
        return RetrievalResponse(
            provider_id=self.config.id,
            query_id=query.id,
            hits=[
                RetrievedHit(
                    rank=1,
                    document_id=self.document_id,
                    title="Example echo hit",
                    text="Example provider output. Replace this with your retrieval adapter's normalized result.",
                )
            ],
        )


def _build(config: ProviderConfig, bundle: DatasetBundle, *_args: Any, **_kwargs: Any) -> Provider:
    del _args, _kwargs
    return ExampleEchoProvider(
        config,
        _capabilities(config.id, config.execution_mode),
        bundle.documents[0].id,
    )


register_provider(
    PLUGIN_KEY,
    definition={
        "name": "Example echo (test-only)",
        "short_description": "Test-only external provider example; returns the first document for every query.",
        "default_settings": {},
        "execution_modes": ["local"],
        "default_execution_mode": "local",
        "requires": "none (local example)",
        "cost_summary": "No network or cost; local example.",
        "limits": ["Not a quality-bearing retriever; always echoes the corpus's first document."],
        "docs_url": "",
        "family": "custom-rag",
    },
    capabilities=_capabilities,
    factory=_build,
)
