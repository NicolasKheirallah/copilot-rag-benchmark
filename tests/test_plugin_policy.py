"""Opt-in static import/dynamic-call policy for provider plugins (not an OS sandbox)."""

from __future__ import annotations

import pytest

from copilot_rag_benchmark.errors import ConfigError
from copilot_rag_benchmark.providers.plugin_policy import (
    audit_plugin_source,
    plugin_confinement_enabled,
)


def test_static_policy_allows_safe_plugin_imports_and_flags_escape_surfaces() -> None:
    safe = '''
from __future__ import annotations
import math
from copilot_rag_benchmark.providers import register_provider
from copilot_rag_benchmark.models import ProviderCapabilities
def f(x):
    return math.sqrt(x)
'''
    result = audit_plugin_source(safe, module_name="safe_plugin")
    assert result["ok"] is True and result["violations"] == []
    assert "not an OS sandbox" in result["limitation"]
    unsafe = '''
import os
import subprocess
from pathlib import Path
from . import relative_plugin
def run():
    return __import__("socket"), eval("1 + 1"), open("/etc/passwd")
'''
    bad = audit_plugin_source(unsafe, module_name="unsafe_plugin")
    assert bad["ok"] is False
    text = "\n".join(bad["violations"])
    for expected in ("import 'os'", "import 'subprocess'", "import 'pathlib'", "relative import", "call '__import__'", "call 'eval'", "call 'open'"):
        assert expected in text
    with pytest.raises(ConfigError, match="invalid Python syntax"):
        audit_plugin_source("def broken(:", module_name="broken_plugin")


def test_confinement_flag_is_explicit_opt_in(monkeypatch) -> None:
    monkeypatch.delenv("COPILOT_RAG_PLUGIN_CONFINEMENT", raising=False)
    assert plugin_confinement_enabled() is False
    monkeypatch.setenv("COPILOT_RAG_PLUGIN_CONFINEMENT", "true")
    assert plugin_confinement_enabled() is True
