"""JUnit XML and SARIF 2.1 formatters for the regression-gate decision."""

from __future__ import annotations

import xml.etree.ElementTree as ET

from copilot_rag_benchmark.ci_formats import render_gate_junit, render_gate_sarif


def _decision(outcome: str) -> dict[str, object]:
    return {
        "decision": outcome,
        "metric": "ndcg@5",
        "max_drop": 0.02,
        "regressed": outcome == "regression_detected",
        "comparison_status": "comparable",
        "rankings_allowed": True,
        "difference": -0.03 if outcome == "regression_detected" else 0.01,
        "ci_low": -0.05,
        "ci_high": 0.01,
        "n": 27,
        "non_inferior": outcome == "no_regression_detected",
        "reason": "reason text with <markup> & detail" if outcome == "inconclusive" else None,
    }


def test_junit_maps_pass_regression_and_unavailable_decisions_without_false_pass() -> None:
    passed = ET.fromstring(render_gate_junit(_decision("no_regression_detected")))
    assert passed.attrib["tests"] == "1" and passed.attrib["failures"] == "0" and passed.attrib["errors"] == "0"
    assert list(passed.find("testcase")) == []
    assert passed.find("properties").find("property[@name='decision']").attrib["value"] == "no_regression_detected"

    regressed = ET.fromstring(render_gate_junit(_decision("regression_detected")))
    assert regressed.attrib["failures"] == "1" and regressed.attrib["errors"] == "0"
    assert regressed.find("testcase/failure").attrib["type"] == "regression_detected"

    inconclusive = ET.fromstring(render_gate_junit(_decision("inconclusive")))
    assert inconclusive.attrib["failures"] == "0" and inconclusive.attrib["errors"] == "1"
    error = inconclusive.find("testcase/error")
    assert error.attrib["type"] == "inconclusive" and "reason text with <markup> & detail" in (error.text or "")


def test_sarif_uses_error_warning_note_mapping_and_preserves_gate_properties() -> None:
    sarif = render_gate_sarif(_decision("inconclusive"))
    assert sarif["$schema"].endswith("sarif-2.1.0.json") and sarif["version"] == "2.1.0"
    result = sarif["runs"][0]["results"][0]
    assert result["ruleId"] == "RAG-REGRESSION-GATE" and result["level"] == "warning"
    assert "inconclusive" in result["message"]["text"] and "<markup>" in result["message"]["text"]
    assert result["properties"]["n"] == 27 and result["properties"]["rankings_allowed"] is True
    assert render_gate_sarif(_decision("regression_detected"))["runs"][0]["results"][0]["level"] == "error"
    assert render_gate_sarif(_decision("no_regression_detected"))["runs"][0]["results"][0]["level"] == "note"
