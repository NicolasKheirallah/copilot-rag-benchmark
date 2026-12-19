"""Built-in provider definitions and safe factory."""

from __future__ import annotations

import hashlib
import hmac
import importlib
import importlib.util
import json
import os
import re
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from ..errors import ConfigError, ProviderError
from ..models import DatasetBundle, ProviderCapabilities, ProviderConfig
from ..util import ensure_within
from ..workspace import Workspace
from .azure_search import AzureSearchProvider, azure_search_capabilities
from .base import Provider
from .chroma import ChromaProvider, chroma_capabilities
from .copilot_retrieval import (
    COPILOT_RETRIEVAL_DOCS_URL,
    CopilotRetrievalProvider,
    copilot_capabilities,
)
from .custom_rest import CustomRestProvider, custom_rest_capabilities
from .graph_search import GRAPH_SEARCH_DOCS_URL, GraphSearchProvider, graph_capabilities
from .http import HttpTransport
from .local_rag import LocalRetrievalProvider, local_capabilities
from .opensearch import OpenSearchProvider, opensearch_capabilities
from .pgvector import PgVectorProvider, pgvector_capabilities
from .plugin_policy import (
    audit_plugin_source,
    plugin_confinement_enabled,
    plugin_isolation_enabled,
    plugin_os_sandbox_enabled,
)
from .qdrant import QdrantProvider, qdrant_capabilities
from .resolver import DocumentResolver
from .weaviate import WeaviateProvider, weaviate_capabilities
from .workiq import WORKIQ_RETRIEVE_DOCS_URL, WorkIQRetrievalProvider, workiq_capabilities

BUILTIN_PROVIDER_KEYS = (
    "local-bm25",
    "local-vector",
    "local-hybrid",
    "local-hybrid-rerank",
    "copilot-retrieval",
    "graph-search",
    "workiq-retrieval",
    "azure-ai-search",
    "custom-rest",
    "opensearch-rest",
    "qdrant-rest",
    "weaviate-rest",
    "chroma-rest",
    "pgvector",
)

PLUGIN_MODULES_ENV = "COPILOT_RAG_PROVIDER_PLUGINS"
PLUGIN_SHA256_ENV = "COPILOT_RAG_PROVIDER_PLUGIN_SHA256"
_PLUGIN_KEY_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,79}$")
_PLUGIN_MODULE_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_PLUGIN_KEYS: list[str] = []
_PLUGIN_FACTORIES: dict[str, Callable[..., Provider]] = {}
_PLUGIN_CAPABILITIES: dict[str, Callable[[str, str], ProviderCapabilities]] = {}
_LOADED_PLUGIN_MODULES: set[str] = set()
_PLUGIN_MODULE_PROVENANCE: dict[str, dict[str, str]] = {}
_ACTIVE_PLUGIN_MODULE: str | None = None


def _plugin_pins() -> dict[str, str]:
    raw = os.environ.get(PLUGIN_SHA256_ENV, "").strip()
    if not raw:
        return {}
    pins: dict[str, str] = {}
    for entry in raw.split(","):
        name, separator, digest = entry.strip().partition("=")
        if not separator or not _PLUGIN_MODULE_RE.fullmatch(name.strip()):
            raise ConfigError(
                f"{PLUGIN_SHA256_ENV} entries must use module.name=<64 lowercase hex sha256>."
            )
        name = name.strip()
        digest = digest.strip().lower()
        if not _SHA256_RE.fullmatch(digest):
            raise ConfigError(f"Invalid SHA-256 pin for plugin module '{name}'.")
        if name in pins:
            raise ConfigError(f"Duplicate SHA-256 pin for plugin module '{name}'.")
        pins[name] = digest
    return pins


def _plugin_source_fingerprint(name: str) -> tuple[str, str]:
    try:
        spec = importlib.util.find_spec(name)
    except (ImportError, ValueError) as exc:
        raise ConfigError(f"Could not load provider plugin module '{name}': {exc}") from exc
    if spec is None:
        raise ConfigError(f"Could not load provider plugin module '{name}': module was not found")
    origin = getattr(spec, "origin", None) if spec is not None else None
    if not isinstance(origin, str) or origin in {"built-in", "frozen"}:
        raise ConfigError(
            f"Provider plugin module '{name}' must resolve to a readable source file for provenance hashing."
        )
    path = Path(origin)
    if not path.is_file():
        raise ConfigError(f"Provider plugin module '{name}' source file is not readable: {origin}")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return digest, str(path.resolve())


def load_provider_plugins(specs: str | None = None) -> tuple[str, ...]:
    """Import explicitly allowed provider-plugin modules.

    ``specs`` defaults to the comma-separated ``COPILOT_RAG_PROVIDER_PLUGINS``
    environment variable. Plugin modules are trusted in-process Python code:
    import them only from sources you control. Each module is expected to call
    :func:`register_provider` while it is imported.
    """

    raw = os.environ.get(PLUGIN_MODULES_ENV, "") if specs is None else specs
    names = tuple(part.strip() for part in raw.split(",") if part.strip())
    for name in names:
        if not _PLUGIN_MODULE_RE.fullmatch(name):
            raise ConfigError(f"Invalid provider plugin module name: {name!r}")
    pins = _plugin_pins()
    unknown_pins = sorted(set(pins) - set(names))
    if unknown_pins:
        raise ConfigError(
            "SHA-256 pins were supplied for unrequested provider plugin module(s): "
            + ", ".join(unknown_pins)
        )
    global _ACTIVE_PLUGIN_MODULE
    for name in names:
        if name in _LOADED_PLUGIN_MODULES:
            if name in pins:
                provenance = _PLUGIN_MODULE_PROVENANCE.get(name)
                if provenance is None or not hmac.compare_digest(
                    str(provenance.get("plugin_source_sha256") or ""), pins[name]
                ):
                    raise ConfigError(
                        f"Provider plugin module '{name}' does not match the requested SHA-256 pin; "
                        "restart with a reviewed module."
                    )
            continue
        if pins and name not in pins:
            raise ConfigError(
                f"{PLUGIN_SHA256_ENV} is set, but provider plugin module '{name}' has no SHA-256 pin."
            )
        fingerprint, resolved_origin = _plugin_source_fingerprint(name)
        if name in pins and not hmac.compare_digest(fingerprint, pins[name]):
            raise ConfigError(
                f"SHA-256 mismatch for provider plugin module '{name}'; refusing to import unpinned code."
            )
        confinement = "static-import-policy" if plugin_confinement_enabled() else "in-process-unconfined"
        if plugin_confinement_enabled():
            audit = audit_plugin_source(Path(resolved_origin).read_text(encoding="utf-8"), module_name=name)
            if not audit["ok"]:
                raise ConfigError(
                    f"Provider plugin '{name}' violates static confinement policy: "
                    + "; ".join(audit["violations"][:8])
                )
        _LOADED_PLUGIN_MODULES.add(name)
        _PLUGIN_MODULE_PROVENANCE[name] = {
            "plugin_module": name,
            "plugin_source_sha256": fingerprint,
            "plugin_source_path": resolved_origin,
            "plugin_integrity": "sha256-pinned" if name in pins else "unpinned-trusted",
            "plugin_confinement": confinement,
        }
        try:
            _ACTIVE_PLUGIN_MODULE = name
            importlib.import_module(name)
        except Exception as exc:
            _LOADED_PLUGIN_MODULES.discard(name)
            _PLUGIN_MODULE_PROVENANCE.pop(name, None)
            raise ConfigError(
                f"Could not load provider plugin module '{name}': {type(exc).__name__}: {exc}"
            ) from exc
        finally:
            _ACTIVE_PLUGIN_MODULE = None
    return names


def _ensure_provider_plugins_loaded() -> None:
    if os.environ.get(PLUGIN_MODULES_ENV, "").strip():
        load_provider_plugins()


def register_provider(
    key: str,
    *,
    definition: Mapping[str, Any],
    capabilities: Callable[[str, str], ProviderCapabilities],
    factory: Callable[..., Provider],
) -> None:
    """Register one trusted provider plugin for this process.

    ``definition`` accepts the same descriptive fields as built-in provider
    definitions plus ``default_execution_mode`` and ``family``. ``capabilities``
    receives ``(provider_id, execution_mode)`` and must return
    :class:`ProviderCapabilities` for that provider id. ``factory`` is called
    with keyword arguments ``config``, ``bundle``, ``workspace`` and
    ``transport`` and must return a :class:`Provider` whose config and
    capability identity match the requested configuration.
    """

    _ensure_provider_plugins_loaded()
    if not isinstance(key, str) or not _PLUGIN_KEY_RE.fullmatch(key):
        raise ConfigError("Provider plugin key must use lowercase letters, digits, '.', '_' or '-' (max 80).")
    if key in _DEFINITIONS or key in _PLUGIN_KEYS:
        raise ConfigError(f"Provider key '{key}' is already registered.")
    if not isinstance(definition, Mapping):
        raise ConfigError("Provider plugin definition must be a mapping.")
    if not callable(capabilities) or not callable(factory):
        raise ConfigError("Provider plugin capabilities and factory must be callable.")
    modes_value = definition.get("execution_modes")
    if not isinstance(modes_value, (list, tuple)) or not modes_value:
        raise ConfigError("Provider plugin definition requires a non-empty execution_modes list.")
    modes = [str(mode) for mode in modes_value]
    if any(mode not in {"local", "live", "fixture"} for mode in modes) or len(set(modes)) != len(modes):
        raise ConfigError("Provider plugin execution_modes must be unique values from local, live or fixture.")
    default_mode = definition.get("default_execution_mode") or ("local" if "local" in modes else modes[0])
    if default_mode not in modes:
        raise ConfigError("Provider plugin default_execution_mode must be one of its execution_modes.")
    default_settings = definition.get("default_settings", {})
    if not isinstance(default_settings, dict):
        raise ConfigError("Provider plugin default_settings must be a mapping.")
    limits = definition.get("limits", [])
    if not isinstance(limits, (list, tuple)):
        raise ConfigError("Provider plugin limits must be a list.")
    family = definition.get("family", "custom-rag")
    if family not in {"custom-rag", "microsoft-365"}:
        raise ConfigError("Provider plugin family must be 'custom-rag' or 'microsoft-365'.")
    try:
        sample_capabilities = capabilities(key, default_mode)
    except Exception as exc:
        raise ConfigError(
            f"Provider plugin '{key}' capabilities failed: {type(exc).__name__}: {exc}"
        ) from exc
    if not isinstance(sample_capabilities, ProviderCapabilities):
        raise ConfigError("Provider plugin capabilities must return ProviderCapabilities.")
    if sample_capabilities.provider_id != key:
        raise ConfigError("Provider plugin capabilities must return the supplied provider_id.")
    normalized: dict[str, Any] = {
        "name": str(definition.get("name") or key),
        "short_description": str(definition.get("short_description") or ""),
        "default_settings": dict(default_settings),
        "execution_modes": modes,
        "default_execution_mode": default_mode,
        "requires": str(definition.get("requires") or ""),
        "cost_summary": str(definition.get("cost_summary") or ""),
        "limits": [str(limit) for limit in limits],
        "docs_url": str(definition.get("docs_url") or ""),
        "family": family,
        "runnable_now": bool(definition.get("runnable_now", default_mode == "local")),
        "credential_env": definition.get("credential_env"),
    }
    if _ACTIVE_PLUGIN_MODULE is not None:
        normalized.update(_PLUGIN_MODULE_PROVENANCE.get(_ACTIVE_PLUGIN_MODULE, {}))
    else:
        normalized["plugin_integrity"] = "trusted-in-process-unpinned"
    _PLUGIN_KEYS.append(key)
    _PLUGIN_FACTORIES[key] = factory
    _PLUGIN_CAPABILITIES[key] = capabilities
    _DEFINITIONS[key] = normalized


_LOCAL_RETRIEVERS = {
    "local-bm25": "bm25",
    "local-vector": "vector",
    "local-hybrid": "hybrid",
    "local-hybrid-rerank": "hybrid-rerank",
}

_DEFINITIONS: dict[str, dict[str, Any]] = {
    "local-bm25": {
        "name": "BM25 baseline",
        "short_description": "Dependency-free lexical retrieval over the same benchmark corpus.",
        "default_settings": {},
        "execution_modes": ["local"],
        "requires": "none",
        "cost_summary": "Local compute only; no API charges.",
        "limits": ["Returns only documents with a positive BM25 score.", "Scores are provider-local and not comparable across providers."],
        "docs_url": "https://github.com/UKPLab/beir",
    },
    "local-vector": {
        "name": "Hashed-vector baseline",
        "short_description": "Deterministic local feature-hashing vector search. A baseline, not a semantic embedding model.",
        "default_settings": {"embedding_model": "hashing", "embedding_dimensions": 512},
        "execution_modes": ["local"],
        "requires": "none",
        "cost_summary": "Local compute only; no API charges.",
        "limits": ["Hashing features capture lexical overlap, not semantics.", "Optional sentence-transformers models require the [embeddings] extra and may download model weights."],
        "docs_url": "https://sbert.net/",
    },
    "local-hybrid": {
        "name": "Hybrid RRF baseline",
        "short_description": "Reciprocal-rank fusion of BM25 and the configured local vector baseline.",
        "default_settings": {"embedding_model": "hashing", "embedding_dimensions": 512, "rrf_k": 60},
        "execution_modes": ["local"],
        "requires": "none",
        "cost_summary": "Local compute only; no API charges.",
        "limits": ["Default fusion is unweighted RRF over rank positions."],
        "docs_url": "https://arxiv.org/abs/2104.08663",
    },
    "local-hybrid-rerank": {
        "name": "Hybrid + lexical rerank",
        "short_description": "Hybrid RRF candidate pool followed by deterministic lexical title/content reranking.",
        "default_settings": {
            "embedding_model": "hashing",
            "embedding_dimensions": 512,
            "rrf_k": 60,
            "rerank_candidates": 30,
            "rerank_weight": 0.35,
        },
        "execution_modes": ["local"],
        "requires": "none",
        "cost_summary": "Local compute only; no API charges.",
        "limits": ["The reranker is lexical, not a neural cross-encoder."],
        "docs_url": "https://github.com/UKPLab/beir",
    },
    "copilot-retrieval": {
        "name": "M365 Copilot Retrieval",
        "short_description": "Hybrid-index extracts from SharePoint, OneDrive, or Copilot connectors via the Microsoft 365 Copilot Retrieval API.",
        "default_settings": {
            "data_source": "sharePoint",
            "resource_metadata": ["title", "author"],
            "billing_mode": "unknown",
            "token_env": "COPILOT_RAG_GRAPH_TOKEN",
        },
        "execution_modes": ["live", "fixture"],
        "requires": "Delegated token; tenant/licensing entitlement for live calls.",
        "cost_summary": "Included with Copilot add-on license, or pay-as-you-go preview at $0.10/API call for eligible tenant-level sources (verify entitlement).",
        "limits": ["Top-25 documents per request", "1,500-character queryString", "One dataSource per request", "200 requests/user/hour documented", "Results are documented unordered"],
        "docs_url": COPILOT_RETRIEVAL_DOCS_URL,
        "credential_env": "COPILOT_RAG_GRAPH_TOKEN",
    },
    "graph-search": {
        "name": "Graph Search",
        "short_description": "Microsoft Search through Microsoft Graph over SharePoint/OneDrive driveItem or listItem content.",
        "default_settings": {
            "entity_types": ["driveItem"],
            "page_size": 25,
            "token_env": "COPILOT_RAG_GRAPH_TOKEN",
        },
        "execution_modes": ["live", "fixture"],
        "requires": "Delegated token; Files.Read.All + Sites.Read.All for files. No app-only mode in this adapter.",
        "cost_summary": "No separate per-call Search API price identified in reviewed public docs; verify tenant licensing.",
        "limits": ["Search API accepts one searchRequest at a time", "Page size up to 1,000 for SharePoint/OneDrive content", "No numeric relevance score; default order is relevance for SharePoint/OneDrive"],
        "docs_url": GRAPH_SEARCH_DOCS_URL,
        "credential_env": "COPILOT_RAG_GRAPH_TOKEN",
    },
    "workiq-retrieval": {
        "name": "Work IQ retrieve",
        "short_description": "Public-preview Work IQ MCP retrieve tool returning grounding content and source metadata across Microsoft 365 and connected sources.",
        "default_settings": {
            "strategy": "grounding",
            "token_env": "COPILOT_RAG_WORKIQ_TOKEN",
        },
        "execution_modes": ["live", "fixture"],
        "requires": "Tenant enabled for Work IQ, delegated token with admin consent (WorkIQAgent.Ask documented), usage-based billing assignment.",
        "cost_summary": "Usage-based Copilot Credits; per-call credit rate not stated in reviewed docs.",
        "limits": ["retrieve tool is public preview", "Tool schema can evolve; read tools/list", "No numeric per-call price in reviewed docs", "Grounding payload uses structuredContent, not content[]"],
        "docs_url": WORKIQ_RETRIEVE_DOCS_URL,
        "credential_env": "COPILOT_RAG_WORKIQ_TOKEN",
    },
    "azure-ai-search": {
        "name": "Azure AI Search (REST)",
        "short_description": "Configurable Azure AI Search REST index querying with explicit field mapping.",
        "family": "custom-rag",
        "default_settings": {
            "endpoint": "",
            "index_name": "",
            "api_version": "2023-11-01",
            "query_type": "simple",
            "api_key_env": "COPILOT_RAG_AZURE_SEARCH_KEY",
            "id_field": "id",
            "title_field": "title",
            "content_field": "content",
            "url_field": "url",
        },
        "execution_modes": ["live", "fixture"],
        "requires": "Azure AI Search endpoint, index name and query API key in an environment variable.",
        "cost_summary": "Customer Azure AI Search service charges apply; not estimated by this adapter.",
        "limits": [
            "No metadata filter mapping or pagination; filtered queries fail closed.",
            "Semantic queryType capped at top 50; simple/full capped at top 1000.",
            "Live Azure index quality, auth and pricing have not been validated; fixture tests only.",
        ],
        "docs_url": "https://learn.microsoft.com/azure/search/search-query-rest-api",
        "credential_env": "COPILOT_RAG_AZURE_SEARCH_KEY",
    },
    "opensearch-rest": {
        "name": "OpenSearch-compatible REST",
        "short_description": "Minimal OpenSearch/Elasticsearch _search adapter for BM25 multi_match queries with mapped source fields.",
        "family": "custom-rag",
        "default_settings": {
            "endpoint": "", "index": "", "query_fields": ["title", "content"],
            "id_field": "_id", "title_field": "title", "content_field": "content", "url_field": "url",
            "auth_env": "COPILOT_RAG_OPENSEARCH_KEY",
        },
        "execution_modes": ["live", "fixture"],
        "requires": "Public HTTPS OpenSearch-compatible endpoint, index name and bearer token in named env variable.",
        "cost_summary": "Depends on self-managed or managed cluster; unknown and never estimated.",
        "limits": ["Only _search multi_match; no filter/pagination mapping.", "No live cluster verified; fixture tests only."],
        "docs_url": "https://opensearch.org/docs/latest/",
        "credential_env": "COPILOT_RAG_OPENSEARCH_KEY",
    },
    "qdrant-rest": {
        "name": "Qdrant REST",
        "short_description": "Qdrant points/query adapter using deterministic local hashing query embeddings and payload mapping.",
        "family": "custom-rag",
        "default_settings": {
            "endpoint": "", "collection": "", "embedding_dimensions": 512,
            "id_field": "id", "title_field": "title", "content_field": "content", "url_field": "url",
            "auth_env": "COPILOT_RAG_QDRANT_KEY",
        },
        "execution_modes": ["live", "fixture"],
        "requires": "Public HTTPS Qdrant endpoint, collection name and bearer token in named env variable.",
        "cost_summary": "Depends on self-managed or managed Qdrant deployment; unknown and never estimated.",
        "limits": ["Query vectors use deterministic hashing dimensions; collection vectors must match.", "No filter/pagination mapping.", "No live cluster verified; fixture tests only."],
        "docs_url": "https://qdrant.tech/documentation/",
        "credential_env": "COPILOT_RAG_QDRANT_KEY",
    },
    "weaviate-rest": {
        "name": "Weaviate GraphQL",
        "short_description": "Minimal Weaviate GraphQL nearVector adapter using deterministic local hashing query embeddings.",
        "family": "custom-rag",
        "default_settings": {
            "endpoint": "", "class_name": "", "embedding_dimensions": 512,
            "id_field": "id", "title_field": "title", "content_field": "content", "url_field": "url",
            "auth_env": "COPILOT_RAG_WEAVIATE_KEY",
        },
        "execution_modes": ["live", "fixture"],
        "requires": "Public HTTPS Weaviate endpoint, class name and bearer token in named env variable.",
        "cost_summary": "Depends on self-managed or managed Weaviate deployment; unknown and never estimated.",
        "limits": ["nearVector uses deterministic hashing dimensions; class vectors must match.", "No filter/pagination mapping.", "No live Weaviate verified; fixture tests only."],
        "docs_url": "https://weaviate.io/developers/weaviate",
        "credential_env": "COPILOT_RAG_WEAVIATE_KEY",
    },
    "chroma-rest": {
        "name": "Chroma REST",
        "short_description": "Minimal Chroma v2 REST collection query adapter using deterministic local hashing query embeddings.",
        "family": "custom-rag",
        "default_settings": {
            "endpoint": "", "tenant": "default_tenant", "database": "default_database",
            "collection": "", "embedding_dimensions": 512,
            "title_field": "title", "url_field": "url", "auth_env": "COPILOT_RAG_CHROMA_KEY",
        },
        "execution_modes": ["live", "fixture"],
        "requires": "Public HTTPS Chroma endpoint, tenant/database/collection and bearer token in named env variable.",
        "cost_summary": "Depends on self-managed or managed Chroma deployment; unknown and never estimated.",
        "limits": ["Collection resolved by name then queried by returned id.", "Query vectors use deterministic hashing dimensions; collection vectors must match.", "No filter/pagination mapping; no live Chroma verified."],
        "docs_url": "https://docs.trychroma.com/",
        "credential_env": "COPILOT_RAG_CHROMA_KEY",
    },
    "pgvector": {
        "name": "pgvector (PostgreSQL)",
        "short_description": "Optional psycopg pgvector cosine-distance adapter using deterministic local hashing query embeddings.",
        "family": "custom-rag",
        "default_settings": {
            "table": "", "embedding_dimensions": 512, "id_column": "id", "title_column": "title",
            "content_column": "content", "url_column": "url", "embedding_column": "embedding",
            "dsn_env": "COPILOT_RAG_PGVECTOR_DSN",
        },
        "execution_modes": ["live", "fixture"],
        "requires": "PostgreSQL DSN in named env variable, pgvector table/column mapping and optional psycopg dependency.",
        "cost_summary": "Depends on PostgreSQL/pgvector deployment; unknown and never estimated.",
        "limits": ["No filter/pagination mapping.", "Query vectors use deterministic hashing dimensions; table vectors must match.", "No live PostgreSQL/pgvector verified; fixture/fake-driver tests only."],
        "docs_url": "https://github.com/pgvector/pgvector",
        "credential_env": "COPILOT_RAG_PGVECTOR_DSN",
    },
    "custom-rest": {
        "name": "Custom REST (JSON)",
        "short_description": "Declarative HTTPS JSON retrieval adapter with explicit request/response field mapping; no Python plugin required.",
        "family": "custom-rag",
        "default_settings": {
            "endpoint": "",
            "request_preset": "generic",
            "method": "POST",
            "query_field": "query",
            "top_field": "top_k",
            "query_param": "q",
            "top_param": "top_k",
            "model": "default",
            "items_path": "results",
            "id_field": "id",
            "title_field": "title",
            "text_field": "content",
            "url_field": "url",
            "score_field": "score",
            "auth_env": "COPILOT_RAG_REST_API_KEY",
            "auth_header": "Authorization",
            "auth_scheme": "Bearer",
        },
        "execution_modes": ["live", "fixture"],
        "requires": "Public HTTPS endpoint, mapped JSON response, optional credential in named env variable.",
        "cost_summary": "Depends on the configured service; unknown and never estimated.",
        "limits": [
            "No metadata filter mapping or pagination; filtered queries fail closed.",
            "Live endpoint validation rejects local/private/link-local addresses, but DNS rebinding requires egress controls.",
            "Fixture/injected-transport tests only; no live custom service is verified.",
        ],
        "docs_url": "",
        "credential_env": "COPILOT_RAG_REST_API_KEY",
    },
}


def _capabilities(key: str, *, provider_id: str, execution_mode: str) -> ProviderCapabilities:
    if key in _PLUGIN_CAPABILITIES:
        return _PLUGIN_CAPABILITIES[key](provider_id, execution_mode)
    if key in _LOCAL_RETRIEVERS:
        return local_capabilities(
            provider_id=provider_id,
            retriever=_LOCAL_RETRIEVERS[key],
            display_name=_DEFINITIONS[key]["name"],
        )
    if key == "copilot-retrieval":
        return copilot_capabilities(provider_id=provider_id, execution_mode=execution_mode)
    if key == "graph-search":
        return graph_capabilities(provider_id=provider_id, execution_mode=execution_mode)
    if key == "workiq-retrieval":
        return workiq_capabilities(provider_id=provider_id, execution_mode=execution_mode)
    if key == "azure-ai-search":
        return azure_search_capabilities(provider_id=provider_id, execution_mode=execution_mode)
    if key == "custom-rest":
        return custom_rest_capabilities(provider_id=provider_id, execution_mode=execution_mode)
    if key == "opensearch-rest":
        return opensearch_capabilities(provider_id=provider_id, execution_mode=execution_mode)
    if key == "qdrant-rest":
        return qdrant_capabilities(provider_id=provider_id, execution_mode=execution_mode)
    if key == "weaviate-rest":
        return weaviate_capabilities(provider_id=provider_id, execution_mode=execution_mode)
    if key == "chroma-rest":
        return chroma_capabilities(provider_id=provider_id, execution_mode=execution_mode)
    if key == "pgvector":
        return pgvector_capabilities(provider_id=provider_id, execution_mode=execution_mode)
    raise ConfigError(f"Unknown provider key: {key}")


RUNTIME_VALIDATED_CAPABILITY_FIELDS = (
    "result_unit",
    "ranking_policy",
    "relevance_scores",
    "max_top_k",
)


def provider_capabilities(config: ProviderConfig) -> ProviderCapabilities:
    """Return the declared capabilities for an existing provider config."""
    _ensure_provider_plugins_loaded()
    if config.provider not in _DEFINITIONS:
        raise ConfigError(f"Unknown provider: {config.provider}")
    return _capabilities(config.provider, provider_id=config.id, execution_mode=config.execution_mode)


def default_provider_config(key: str, *, config_id: str | None = None, name: str | None = None) -> ProviderConfig:
    _ensure_provider_plugins_loaded()
    if key not in _DEFINITIONS:
        raise ConfigError(f"Unknown provider: {key}. Available: {', '.join(_DEFINITIONS)}")
    definition = _DEFINITIONS[key]
    default_mode = definition.get("default_execution_mode", "local" if key in _LOCAL_RETRIEVERS else "live")
    configuration = ProviderConfig(
        id=config_id or key,
        provider=key,
        name=name or str(definition["name"]),
        settings=dict(definition["default_settings"]),
        execution_mode=default_mode,
    )
    if default_mode == "local":
        configuration = configuration.model_copy(update={"indexing_status": "complete"})
    return configuration


def provider_definitions() -> list[dict[str, Any]]:
    _ensure_provider_plugins_loaded()
    result: list[dict[str, Any]] = []
    for key in [*BUILTIN_PROVIDER_KEYS, *_PLUGIN_KEYS]:
        definition = _DEFINITIONS[key]
        local = key in _LOCAL_RETRIEVERS
        is_plugin = key not in BUILTIN_PROVIDER_KEYS
        execution_mode = definition.get("default_execution_mode", "local" if local else "live")
        caps = _capabilities(key, provider_id=key, execution_mode=execution_mode)
        credential_env = definition.get("credential_env")
        family = definition.get(
            "family",
            "custom-rag" if (is_plugin or local or key in {"azure-ai-search", "custom-rest", "opensearch-rest", "qdrant-rest", "weaviate-rest", "chroma-rest", "pgvector"}) else "microsoft-365",
        )
        item: dict[str, Any] = {
            "key": key,
            "name": definition["name"],
            "family": family,
            "short_description": definition["short_description"],
            "default_settings": definition["default_settings"],
            "execution_modes": definition["execution_modes"],
            "default_execution_mode": execution_mode,
            "requires": definition["requires"],
            "cost_summary": definition["cost_summary"],
            "limits": definition["limits"],
            "docs_url": definition["docs_url"],
            "live_verified": local and not is_plugin,
            "runnable_now": local if not is_plugin else bool(definition.get("runnable_now", execution_mode == "local")),
            "credential_env": credential_env,
            "credential_present": bool((os.environ.get(credential_env) or "").strip())
            if credential_env
            else None,
            "plugin_integrity": definition.get("plugin_integrity") if is_plugin else None,
            "plugin_source_sha256": definition.get("plugin_source_sha256") if is_plugin else None,
            "plugin_module": definition.get("plugin_module") if is_plugin else None,
            "plugin_source_path": definition.get("plugin_source_path") if is_plugin else None,
            "capabilities": caps.model_dump(mode="json"),
            "capability_contract": {
                "schema": "provider-capability-contract-v1",
                "runtime_validation": "observed_capability_contract",
                "runtime_validated_fields": list(RUNTIME_VALIDATED_CAPABILITY_FIELDS),
            },
        }
        result.append(item)
    return result


def _load_fixture_responses(path_value: str, *, workspace: Workspace) -> dict[str, Any]:
    path = Path(path_value).expanduser()
    if not path.is_absolute():
        path = workspace.root / path
    try:
        path = ensure_within(workspace.root, path)
    except ValueError as exc:
        raise ConfigError(
            "Provider fixture_path must resolve inside the workspace; absolute or '..' paths are refused."
        ) from exc
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ConfigError(f"Provider fixture_path does not exist: {path}") from exc
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigError(f"Provider fixture_path is not readable JSON: {path}: {exc}") from exc
    if isinstance(payload, dict) and isinstance(payload.get("responses"), dict):
        return payload["responses"]
    if not isinstance(payload, dict):
        raise ConfigError("Provider fixture JSON must be an object mapping query ids to recorded responses.")
    return payload


def create_provider(
    config: ProviderConfig,
    *,
    workspace: Workspace,
    bundle: DatasetBundle,
    transport: HttpTransport | None = None,
    resolver: DocumentResolver | None = None,
) -> Provider:
    """Create one built-in provider for a dataset.

    `transport` is the injectable HTTP seam used by adapter tests. Fixture
    execution uses recorded raw provider-shaped responses from local JSON.
    """

    key = config.provider
    _ensure_provider_plugins_loaded()
    if key not in _DEFINITIONS:
        raise ConfigError(f"Unknown provider: {key}. Available: {', '.join(_DEFINITIONS)}")
    definition = _DEFINITIONS[key]
    if config.execution_mode not in definition["execution_modes"]:
        raise ConfigError(
            f"Provider '{key}' execution_mode '{config.execution_mode}' is not supported. "
            f"Choose one of: {', '.join(definition['execution_modes'])}."
        )
    if key in _PLUGIN_FACTORIES:
        try:
            if plugin_isolation_enabled() or plugin_os_sandbox_enabled():
                from .plugin_subprocess import SubprocessPluginProvider
                provider = SubprocessPluginProvider(
                    key=key, config=config,
                    capabilities=_capabilities(key, provider_id=config.id, execution_mode=config.execution_mode),
                    bundle=bundle, workspace=workspace,
                )
            else:
                provider = _PLUGIN_FACTORIES[key](
                    config=config,
                    bundle=bundle,
                    workspace=workspace,
                    transport=transport,
                )
        except ConfigError:
            raise
        except ProviderError:
            raise
        except Exception as exc:
            raise ConfigError(
                f"Provider plugin '{key}' factory failed: {type(exc).__name__}: {exc}"
            ) from exc
        if not isinstance(provider, Provider):
            raise ConfigError("Provider plugin factory must return a Provider instance.")
        if provider.config != config:
            raise ConfigError("Provider plugin returned a provider with a different configuration.")
        if provider.capabilities.provider_id != config.id:
            raise ConfigError("Provider plugin capabilities do not match the configured provider id.")
        return provider
    local = key in _LOCAL_RETRIEVERS
    fixture_responses: dict[str, Any] | None = None
    if config.execution_mode == "fixture":
        fixture_path = config.settings.get("fixture_path")
        if not isinstance(fixture_path, str) or not fixture_path.strip():
            raise ConfigError("Fixture execution requires settings.fixture_path pointing to recorded raw provider responses.")
        fixture_responses = _load_fixture_responses(fixture_path, workspace=workspace)
    capabilities = _capabilities(key, provider_id=config.id, execution_mode=config.execution_mode)
    doc_resolver = resolver or DocumentResolver(bundle.documents)
    if local:
        return LocalRetrievalProvider(
            config,
            capabilities,
            bundle,
            retriever=_LOCAL_RETRIEVERS[key],
        )
    if key == "copilot-retrieval":
        return CopilotRetrievalProvider(
            config,
            capabilities,
            resolver=doc_resolver,
            transport=transport,
            fixture_responses=fixture_responses,
        )
    if key == "graph-search":
        return GraphSearchProvider(
            config,
            capabilities,
            resolver=doc_resolver,
            transport=transport,
            fixture_responses=fixture_responses,
        )
    if key == "workiq-retrieval":
        return WorkIQRetrievalProvider(
            config,
            capabilities,
            resolver=doc_resolver,
            fixture_responses=fixture_responses,
        )
    if key == "azure-ai-search":
        return AzureSearchProvider(
            config,
            capabilities,
            resolver=doc_resolver,
            transport=transport,
            fixture_responses=fixture_responses,
        )
    if key == "custom-rest":
        return CustomRestProvider(
            config,
            capabilities,
            resolver=doc_resolver,
            transport=transport,
            fixture_responses=fixture_responses,
        )
    if key == "opensearch-rest":
        return OpenSearchProvider(
            config,
            capabilities,
            resolver=doc_resolver,
            transport=transport,
            fixture_responses=fixture_responses,
        )
    if key == "qdrant-rest":
        return QdrantProvider(
            config,
            capabilities,
            resolver=doc_resolver,
            transport=transport,
            fixture_responses=fixture_responses,
        )
    if key == "weaviate-rest":
        return WeaviateProvider(
            config,
            capabilities,
            resolver=doc_resolver,
            transport=transport,
            fixture_responses=fixture_responses,
        )
    if key == "chroma-rest":
        return ChromaProvider(
            config,
            capabilities,
            resolver=doc_resolver,
            transport=transport,
            fixture_responses=fixture_responses,
        )
    if key == "pgvector":
        return PgVectorProvider(
            config,
            capabilities,
            resolver=doc_resolver,
            fixture_responses=fixture_responses,
        )
    raise ConfigError(f"Provider factory is not implemented for {key}")
