"""Machine-readable CI formatters derived from one regression-gate decision."""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any
from xml.etree import ElementTree as ET

from . import __version__

SARIF_SCHEMA = "https://json.schemastore.org/sarif-2.1.0.json"
SARIF_RULE_ID = "RAG-REGRESSION-GATE"


def _property_value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _detail(decision: Mapping[str, Any]) -> str:
    parts = [str(decision.get("reason") or ""), str(decision.get("rule") or ""), str(decision.get("caveat") or "")]
    return "\n".join(part for part in parts if part)


def render_gate_junit(decision: Mapping[str, Any]) -> str:
    """Render one JUnit testsuite representing the gate decision (no skipped pass)."""

    outcome = str(decision["decision"])
    passed = outcome == "no_regression_detected"
    failure = outcome == "regression_detected"
    suite = ET.Element(
        "testsuite",
        {
            "name": "copilot-rag-benchmark regression gate",
            "tests": "1",
            "failures": "1" if failure else "0",
            "errors": "0" if passed or failure else "1",
            "skipped": "0",
        },
    )
    properties = ET.SubElement(suite, "properties")
    for name in (
        "decision", "metric", "max_drop", "regressed", "comparison_status", "rankings_allowed",
        "difference", "ci_low", "ci_high", "n", "non_inferior", "non_inferiority_tolerance",
    ):
        if name in decision and decision[name] is not None:
            ET.SubElement(properties, "property", {"name": name, "value": _property_value(decision[name])})
    testcase = ET.SubElement(
        suite,
        "testcase",
        {
            "classname": "copilot_rag_benchmark.regression_gate",
            "name": f"{decision['metric']} regression gate",
        },
    )
    if not passed:
        element = ET.SubElement(
            testcase,
            "failure" if failure else "error",
            {
                "type": outcome,
                "message": f"Regression gate decision: {outcome} for {decision['metric']} (max drop {decision['max_drop']}).",
            },
        )
        element.text = _detail(decision)
    ET.indent(suite, space="  ")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(suite, encoding="unicode") + "\n"


def render_gate_sarif(decision: Mapping[str, Any]) -> dict[str, Any]:
    """Render one SARIF 2.1.0 result for the same gate decision."""

    outcome = str(decision["decision"])
    level = "error" if outcome == "regression_detected" else "note" if outcome == "no_regression_detected" else "warning"
    message = f"Regression gate on {decision['metric']} (max drop {decision['max_drop']}): {outcome}."
    detail = _detail(decision)
    if detail:
        message += " " + detail
    properties = {
        name: decision[name]
        for name in (
            "decision", "metric", "max_drop", "regressed", "comparison_status", "rankings_allowed",
            "difference", "ci_low", "ci_high", "n", "non_inferior", "non_inferiority_tolerance",
        )
        if name in decision and decision[name] is not None
    }
    return {
        "$schema": SARIF_SCHEMA,
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "Copilot RAG Benchmark",
                        "version": __version__,
                        "rules": [
                            {
                                "id": SARIF_RULE_ID,
                                "name": "RegressionGate",
                                "shortDescription": {"text": "Paired benchmark regression gate over one metric."},
                                "fullDescription": {
                                    "text": (
                                        "Reports the deterministic gate decision derived from paired bootstrap CI and "
                                        "declared maximum drop. Inconclusive/unavailable decisions are not passes."
                                    )
                                },
                                "defaultConfiguration": {"level": "warning"},
                            }
                        ],
                    }
                },
                "results": [
                    {
                        "ruleId": SARIF_RULE_ID,
                        "level": level,
                        "message": {"text": message},
                        "properties": properties,
                    }
                ],
            }
        ],
    }


def gate_sarif_text(decision: Mapping[str, Any]) -> str:
    return json.dumps(render_gate_sarif(decision), indent=2, ensure_ascii=False) + "\n"
