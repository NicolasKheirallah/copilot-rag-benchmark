"""Opt-in static import/capability policy for provider plugin sources.

This is defense-in-depth source review, not an OS sandbox: Python dynamic
execution can bypass static checks, so process/OS isolation remains separate.
"""

from __future__ import annotations

import ast
import os

from ..errors import ConfigError

PLUGIN_CONFINEMENT_ENV = "COPILOT_RAG_PLUGIN_CONFINEMENT"
PLUGIN_ISOLATION_ENV = "COPILOT_RAG_PLUGIN_ISOLATION"
PLUGIN_OS_SANDBOX_ENV = "COPILOT_RAG_PLUGIN_OS_SANDBOX"
ALLOWED_IMPORT_ROOTS = frozenset(
    {
        "copilot_rag_benchmark", "__future__", "math", "statistics", "decimal",
        "fractions", "itertools", "functools", "collections", "operator", "json",
        "re", "dataclasses", "typing", "enum", "datetime", "hashlib", "hmac",
        "base64", "uuid", "unicodedata",
    }
)
FORBIDDEN_CALLS = frozenset({"__import__", "eval", "exec", "compile", "open", "input", "breakpoint"})


def plugin_confinement_enabled() -> bool:
    return os.environ.get(PLUGIN_CONFINEMENT_ENV, "").strip().lower() in {"1", "true", "yes", "on"}


def audit_plugin_source(source: str, *, module_name: str) -> dict:
    """Reject imports outside the allowlist and common dynamic-escape calls."""

    try:
        tree = ast.parse(source, filename=module_name)
    except SyntaxError as exc:
        raise ConfigError(f"Provider plugin '{module_name}' has invalid Python syntax: {exc.msg}") from exc
    violations: list[str] = []
    for node in ast.walk(tree):
        modules: list[str] = []
        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                violations.append(f"relative import at line {node.lineno}")
                continue
            if node.module:
                modules = [node.module]
        for module in modules:
            root = module.split(".", 1)[0]
            if root not in ALLOWED_IMPORT_ROOTS:
                violations.append(f"disallowed import '{module}' at line {node.lineno}")
        if isinstance(node, ast.Call):
            name = node.func.id if isinstance(node.func, ast.Name) else (
                node.func.attr if isinstance(node.func, ast.Attribute) else None
            )
            if name in FORBIDDEN_CALLS:
                violations.append(f"disallowed call '{name}' at line {node.lineno}")
    return {
        "ok": not violations,
        "module": module_name,
        "policy": "allowlist-imports-and-deny-dynamic-calls-v1",
        "violations": violations,
        "limitation": "Static source review only; not an OS sandbox or proof against obfuscated dynamic escapes.",
    }



def plugin_isolation_enabled() -> bool:
    return os.environ.get(PLUGIN_ISOLATION_ENV, "").strip().lower() in {"1", "true", "yes", "on"}



def plugin_os_sandbox_enabled() -> bool:
    return os.environ.get(PLUGIN_OS_SANDBOX_ENV, "").strip().lower() in {"1", "true", "yes", "on"}
