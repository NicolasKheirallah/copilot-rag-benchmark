"""Explicit trusted provider-plugin registration, factory routing and CLI loading."""

from __future__ import annotations

import hashlib
import json
import sys
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from copilot_rag_benchmark.api import build_config_from_payload
from copilot_rag_benchmark.cli import _run_config_from_file, app
from copilot_rag_benchmark.datasets import content_sha256
from copilot_rag_benchmark.errors import ConfigError
from copilot_rag_benchmark.models import (
    ProviderCapabilities,
    ProviderConfig,
    RetrievalResponse,
    RetrievedHit,
)
from copilot_rag_benchmark.providers import (
    Provider,
    create_provider,
    default_provider_config,
    load_provider_plugins,
    provider_definitions,
    register_provider,
)
from copilot_rag_benchmark.providers import registry as provider_registry
from copilot_rag_benchmark.store import RunStore
from copilot_rag_benchmark.workspace import Workspace


@pytest.fixture(autouse=True)
def _restore_provider_plugin_state() -> Callable[[], None]:
    snapshot = {
        "keys": list(provider_registry._PLUGIN_KEYS),
        "factories": dict(provider_registry._PLUGIN_FACTORIES),
        "capabilities": dict(provider_registry._PLUGIN_CAPABILITIES),
        "definitions": dict(provider_registry._DEFINITIONS),
        "loaded": set(provider_registry._LOADED_PLUGIN_MODULES),
        "provenance": dict(provider_registry._PLUGIN_MODULE_PROVENANCE),
    }

    def restore() -> None:
        provider_registry._PLUGIN_KEYS[:] = snapshot["keys"]
        provider_registry._PLUGIN_FACTORIES.clear()
        provider_registry._PLUGIN_FACTORIES.update(snapshot["factories"])
        provider_registry._PLUGIN_CAPABILITIES.clear()
        provider_registry._PLUGIN_CAPABILITIES.update(snapshot["capabilities"])
        provider_registry._DEFINITIONS.clear()
        provider_registry._DEFINITIONS.update(snapshot["definitions"])
        provider_registry._LOADED_PLUGIN_MODULES.clear()
        provider_registry._LOADED_PLUGIN_MODULES.update(snapshot["loaded"])
        provider_registry._PLUGIN_MODULE_PROVENANCE.clear()
        provider_registry._PLUGIN_MODULE_PROVENANCE.update(snapshot["provenance"])

    yield restore
    restore()


def _plugin_capabilities(provider_id: str, execution_mode: str) -> ProviderCapabilities:
    assert execution_mode == "local"
    return ProviderCapabilities(
        provider_id=provider_id,
        display_name="Test echo plugin",
        family="custom-rag",
        description="Test-only deterministic provider plugin.",
        auth_requirements="none",
        licensing="test fixture only",
        maturity="reference",
    )


class _EchoPluginProvider(Provider):
    def __init__(self, config: ProviderConfig, capabilities: ProviderCapabilities, document_id: str) -> None:
        super().__init__(config, capabilities)
        self.document_id = document_id

    def execute(self, query: Any, *, limit: int, timeout_seconds: float) -> RetrievalResponse:
        return RetrievalResponse(
            provider_id=self.config.id,
            query_id=query.id,
            hits=[
                RetrievedHit(
                    rank=1,
                    document_id=self.document_id,
                    title="Plugin echo",
                    text="Deterministic plugin evidence returned by the test-only provider.",
                )
            ],
        )


def _definition() -> dict[str, Any]:
    return {
        "name": "Test echo plugin",
        "short_description": "Test-only local provider registered through the public plugin API.",
        "default_settings": {},
        "execution_modes": ["local"],
        "requires": "none",
        "cost_summary": "Local test fixture only.",
        "limits": ["Test-only provider; not a production retrieval adapter."],
        "docs_url": "",
        "family": "custom-rag",
    }


def test_registered_plugin_is_listed_configured_created_and_runs(
    workspace: Workspace,
    bundle,
    config_factory,
    run_local,
) -> None:
    key = "test-echo-plugin"
    register_provider(
        key,
        definition=_definition(),
        capabilities=_plugin_capabilities,
        factory=lambda *, config, bundle, workspace, transport: _EchoPluginProvider(
            config, _plugin_capabilities(config.id, config.execution_mode), bundle.documents[0].id
        ),
    )

    by_key = {item["key"]: item for item in provider_definitions()}
    assert len(provider_definitions()) == len(provider_registry.BUILTIN_PROVIDER_KEYS) + 1
    item = by_key[key]
    assert item["family"] == "custom-rag"
    assert item["default_execution_mode"] == "local"
    assert item["execution_modes"] == ["local"]
    assert item["runnable_now"] is True and item["live_verified"] is False
    assert item["capabilities"]["provider_id"] == key
    assert key not in provider_registry.BUILTIN_PROVIDER_KEYS

    config = default_provider_config(key)
    assert config.provider == key and config.execution_mode == "local"
    assert config.indexing_status == "complete"
    provider = create_provider(config, workspace=workspace, bundle=bundle)
    assert isinstance(provider, _EchoPluginProvider)
    assert provider.config.id == config.id

    query = next(query for query in bundle.queries if not query.filters)
    run_config = config_factory(keys=("local-bm25",), k=5, bootstrap_samples=10).model_copy(
        update={"providers": [config], "query_ids": [query.id]}
    )
    result = run_local(config=run_config)
    assert result["status"] == "completed" and isinstance(result["run_id"], str)
    with RunStore(workspace) as store:
        item = next(item for item in store.items(result["run_id"]) if item["provider_id"] == key)
    assert item["status"] == "completed"
    assert item["response"] is not None and item["response"].provider_id == key


def test_plugin_registration_rejects_builtin_conflicts_invalid_metadata_and_bad_capability_identity(
    workspace: Workspace, bundle
) -> None:
    with pytest.raises(ConfigError, match="already registered"):
        register_provider(
            "local-bm25",
            definition=_definition(),
            capabilities=_plugin_capabilities,
            factory=lambda **_: object(),
        )
    for bad_key in ("UpperKey", "-leading-dash", "with space", ""):
        with pytest.raises(ConfigError, match="lowercase|key"):
            register_provider(
                bad_key,
                definition=_definition(),
                capabilities=_plugin_capabilities,
                factory=lambda **_: object(),
            )
    with pytest.raises(ConfigError, match="execution_modes"):
        register_provider(
            "test-bad-size",
            definition={**_definition(), "execution_modes": []},
            capabilities=_plugin_capabilities,
            factory=lambda **_: object(),
        )

    def wrong_identity(_provider_id: str, _execution_mode: str) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_id="someone-else",
            display_name="Wrong identity",
            family="custom-rag",
            description="Invalid test fixture.",
            auth_requirements="none",
            licensing="test",
            maturity="reference",
        )

    with pytest.raises(ConfigError, match="supplied provider_id"):
        register_provider(
            "test-wrong-capabilities",
            definition=_definition(),
            capabilities=wrong_identity,
            factory=lambda **_: object(),
        )

    register_provider(
        "test-bad-factory",
        definition=_definition(),
        capabilities=_plugin_capabilities,
        factory=lambda **_: object(),
    )
    with pytest.raises(ConfigError, match="must return a Provider"):
        create_provider(
            default_provider_config("test-bad-factory"),
            workspace=workspace,
            bundle=bundle,
        )


def test_cli_loads_provider_plugin_from_explicit_env_module(
    workspace: Workspace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module_name = f"test_provider_plugin_{uuid.uuid4().hex[:10]}"
    source = "\n".join(
        [
            "from copilot_rag_benchmark.models import ProviderCapabilities",
            "from copilot_rag_benchmark.providers import register_provider",
            "def _cap(provider_id, execution_mode):",
            "    return ProviderCapabilities(provider_id=provider_id, display_name='CLI load plugin',",
            "        family='custom-rag', description='CLI plugin load test.',",
            "        auth_requirements='none', licensing='test', maturity='reference')",
            "def _factory(**_):",
            "    raise RuntimeError('factory is not needed for listing')",
            "register_provider('test-cli-plugin', definition={'name': 'CLI load plugin', 'execution_modes': ['local']},",
            "    capabilities=_cap, factory=_factory)",
        ]
    )
    (tmp_path / f"{module_name}.py").write_text(source, encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setenv(provider_registry.PLUGIN_MODULES_ENV, module_name)
    try:
        definitions = {item["key"]: item for item in provider_definitions()}
        assert "test-cli-plugin" in definitions
        assert definitions["test-cli-plugin"]["live_verified"] is False
        assert definitions["test-cli-plugin"]["runnable_now"] is True

        result = CliRunner().invoke(app, ["providers", "list", "--json"])
        assert result.exit_code == 0, result.output
        listed = [item["key"] for item in json.loads(result.stdout)["providers"]]
        assert "test-cli-plugin" in listed
    finally:
        sys.modules.pop(module_name, None)


def test_api_and_cli_config_paths_use_plugin_default_local_mode(workspace: Workspace, bundle) -> None:
    register_provider(
        "test-config-plugin",
        definition=_definition(),
        capabilities=_plugin_capabilities,
        factory=lambda **_: object(),
    )

    config = build_config_from_payload(
        {"providers": [{"provider": "test-config-plugin"}], "k": 5},
        bundle=bundle,
        workspace=workspace,
    )
    provider = config.providers[0]
    assert provider.provider == "test-config-plugin"
    assert provider.execution_mode == "local"
    assert provider.indexing_status == "complete"
    assert provider.corpus_binding == content_sha256(bundle)

    from_file = _run_config_from_file({"providers": [{"provider": "test-config-plugin"}]}, bundle)
    assert from_file.providers[0].execution_mode == "local"
    assert from_file.providers[0].corpus_binding == content_sha256(bundle)


def test_plugin_module_loader_reports_bad_module_and_does_not_keep_it_loaded() -> None:
    with pytest.raises(ConfigError, match="Could not load provider plugin module"):
        load_provider_plugins("definitely_missing_provider_plugin_module")
    assert "definitely_missing_provider_plugin_module" not in provider_registry._LOADED_PLUGIN_MODULES


def test_providers_list_reports_bad_plugin_env_through_structured_json_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(provider_registry.PLUGIN_MODULES_ENV, "definitely_missing_provider_plugin_module")
    result = CliRunner().invoke(app, ["providers", "list", "--json"])
    assert result.exit_code == 2
    payload = json.loads(result.stdout)
    assert payload["ok"] is False
    assert payload["error"]["code"] == "CONFIG_ERROR"
    assert "Could not load provider plugin module" in payload["error"]["message"]


def _write_pinned_plugin(tmp_path: Path, module_name: str, key: str) -> tuple[bytes, str]:
    source = (
        "from copilot_rag_benchmark.models import ProviderCapabilities\n"
        "from copilot_rag_benchmark.providers import register_provider\n"
        "def _cap(provider_id, execution_mode):\n"
        "    return ProviderCapabilities(provider_id=provider_id, display_name='Pinned plugin',\n"
        "        family='custom-rag', description='Pin test.',\n"
        "        auth_requirements='none', licensing='test', maturity='reference')\n"
        "def _factory(**_):\n"
        "    raise RuntimeError('factory not needed')\n"
        f"register_provider({key!r}, definition={{'name': 'Pinned plugin', 'execution_modes': ['local']}},\n"
        "    capabilities=_cap, factory=_factory)\n"
    ).encode()
    (tmp_path / f"{module_name}.py").write_bytes(source)
    return source, hashlib.sha256(source).hexdigest()


def test_plugin_sha256_pin_is_verified_before_import_and_recorded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module_name = f"pinned_plugin_{uuid.uuid4().hex[:10]}"
    key = f"test-pinned-{uuid.uuid4().hex[:8]}"
    source, digest = _write_pinned_plugin(tmp_path, module_name, key)
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setenv(provider_registry.PLUGIN_MODULES_ENV, module_name)
    monkeypatch.setenv(provider_registry.PLUGIN_SHA256_ENV, f"{module_name}={digest}")
    try:
        assert load_provider_plugins() == (module_name,)
        by_key = {item["key"]: item for item in provider_definitions()}
        item = by_key[key]
        assert item["plugin_integrity"] == "sha256-pinned"
        assert item["plugin_source_sha256"] == digest
        assert item["plugin_module"] == module_name
        assert item["plugin_source_path"].endswith(f"{module_name}.py")
        assert key not in provider_registry.BUILTIN_PROVIDER_KEYS
    finally:
        sys.modules.pop(module_name, None)


def test_plugin_sha256_pin_rejects_mismatch_missing_and_malformed_before_import(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module_name = f"unpinned_plugin_{uuid.uuid4().hex[:10]}"
    source = (
        "raise RuntimeError('must not execute')\n"
        f"OPENED = '{module_name}'\n"
    ).encode()
    (tmp_path / f"{module_name}.py").write_bytes(source)
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setenv(provider_registry.PLUGIN_MODULES_ENV, module_name)
    monkeypatch.setenv(provider_registry.PLUGIN_SHA256_ENV, f"{module_name}={'0' * 64}")
    with pytest.raises(ConfigError, match="SHA-256 mismatch"):
        load_provider_plugins()
    assert module_name not in sys.modules
    assert module_name not in provider_registry._LOADED_PLUGIN_MODULES

    other = f"other_plugin_{uuid.uuid4().hex[:10]}"
    other_source = b"PLUGIN_SAFE = True\n"
    (tmp_path / f"{other}.py").write_bytes(other_source)
    monkeypatch.setenv(provider_registry.PLUGIN_MODULES_ENV, f"{other},{module_name}")
    monkeypatch.setenv(provider_registry.PLUGIN_SHA256_ENV, f"{other}={hashlib.sha256(other_source).hexdigest()}")
    with pytest.raises(ConfigError, match="no SHA-256 pin"):
        load_provider_plugins()
    assert module_name not in sys.modules
    sys.modules.pop(other, None)

    monkeypatch.setenv(provider_registry.PLUGIN_MODULES_ENV, module_name)
    for bad in ("malformed", f"{module_name}=xyz", f"{module_name}={'a' * 64},{module_name}={'b' * 64}", f"bad-name={'a' * 64}"):
        monkeypatch.setenv(provider_registry.PLUGIN_SHA256_ENV, bad)
        with pytest.raises(ConfigError):
            load_provider_plugins()
    monkeypatch.setenv(provider_registry.PLUGIN_SHA256_ENV, f"not_requested_plugin={'a' * 64}")
    with pytest.raises(ConfigError, match="unrequested"):
        load_provider_plugins()
    assert module_name not in sys.modules
    for bad_name in ("bad-module", "with space", "__import__"):
        with pytest.raises(ConfigError):
            load_provider_plugins(bad_name)
