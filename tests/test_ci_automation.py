"""Static CI action/workflow wiring checks (no live GitHub execution)."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_regression_gate_action_wires_same_cli_gate_and_outputs() -> None:
    text = (ROOT / ".github/actions/regression-gate/action.yml").read_text(encoding="utf-8")
    assert "using: composite" in text
    for name in ("baseline-run", "baseline-provider", "candidate-run", "candidate-provider", "gate-metric", "max-drop"):
        assert f"  {name}:" in text
    for output in ("junit-path", "sarif-path", "json-path"):
        assert f"  {output}:" in text
    assert "uv run copilot-rag-benchmark -w \"$CRB_WORKSPACE\" compare" in text
    assert "--fail-on-regression --require-gate-evidence" in text
    assert "--junit-output \"$junit\" --sarif-output \"$sarif\" --json" in text
    assert "status=${PIPESTATUS[0]}" in text and 'exit "$status"' in text
    assert "CRB_BASELINE_RUN: ${{ inputs.baseline-run }}" in text


def test_scheduled_regression_workflow_is_template_and_calls_local_action() -> None:
    text = (ROOT / "examples/github-actions/scheduled-regression-gate.yml").read_text(encoding="utf-8")
    assert "schedule:" in text and "cron:" in text and "workflow_dispatch:" in text
    assert "copilot-rag-benchmark-baseline" in text
    assert "COPILOT_RAG_BASELINE_ARTIFACT_RUN_ID" in text and "COPILOT_RAG_BASELINE_RUN_ID" in text
    assert "uses: ./.github/actions/regression-gate" in text
    assert "name: copilot-rag-benchmark-gate-evidence" in text
    assert "if: always()" in text
    assert "baseline-provider: local-bm25" in text and "candidate-provider: local-hybrid" in text
    assert not (ROOT / ".github/workflows/scheduled-regression-gate.yml").exists()
