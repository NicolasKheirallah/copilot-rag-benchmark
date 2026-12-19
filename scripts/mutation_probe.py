#!/usr/bin/env python3
"""Small deterministic mutation campaign over metric arithmetic/comparisons.

Each mutant is compiled in a temporary copy of the package and exercised with
the focused metric tests. This is a bounded mutation probe, not a full
coverage-guided fuzzer or complete mutation-testing platform.
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = "src/copilot_rag_benchmark/metrics.py"
TESTS = ["tests/test_metrics.py"]


@dataclass(frozen=True)
class Mutant:
    rule: str
    line: int
    column: int
    original: str
    replacement: str

    @property
    def id(self) -> str:
        return f"metrics.py:{self.line}:{self.column}:{self.rule}"


_BIN = {
    ast.Add: ("+", "-"), ast.Sub: ("-", "+"), ast.Mult: ("*", "//"),
    ast.Div: ("/", "*"), ast.FloorDiv: ("//", "*"), ast.Mod: ("%", "//"),
}
_CMP = {
    ast.Lt: ("<", "<="), ast.LtE: ("<=", "<"), ast.Gt: (">", ">="),
    ast.GtE: (">=", ">"), ast.Eq: ("==", "!="), ast.NotEq: ("!=", "=="),
}


def collect_mutants(source: str) -> list[Mutant]:
    tree = ast.parse(source)
    lines = source.splitlines(keepends=True)
    found: dict[tuple[int, int], Mutant] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.BinOp) and type(node.op) in _BIN:
            left, right = node.left, node.right
            mapping = _BIN[type(node.op)]
        elif isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in _CMP:
            left, right = node.left, node.comparators[0]
            mapping = _CMP[type(node.ops[0])]
        elif isinstance(node, ast.BoolOp) and isinstance(node.op, (ast.And, ast.Or)):
            left, right = node.values[0], node.values[1]
            mapping = ("and", "or") if isinstance(node.op, ast.And) else ("or", "and")
        else:
            continue
        if left.end_lineno != right.lineno or left.end_lineno is None or right.col_offset is None:
            continue
        line_index = left.end_lineno - 1
        start, end = left.end_col_offset, right.col_offset
        if start is None or not 0 <= start < end <= len(lines[line_index]):
            continue
        if lines[line_index][:start].strip().startswith("#"):
            continue
        segment = lines[line_index][start:end]
        position = segment.find(mapping[0])
        if position < 0:
            continue
        # Ensure the operator token is standalone rather than part of a longer token.
        before = segment[position - 1] if position > 0 else " "
        after = segment[position + len(mapping[0])] if position + len(mapping[0]) < len(segment) else " "
        if mapping[0].isalnum() and (before.isalnum() or after.isalnum()):
            continue
        column = start + position
        if isinstance(node, ast.BinOp):
            operator_name = type(node.op).__name__
        elif isinstance(node, ast.Compare):
            operator_name = type(node.ops[0]).__name__
        else:
            operator_name = type(node.op).__name__
        rule = f"{operator_name}->{mapping[1]}"
        found[(line_index + 1, column)] = Mutant(rule, line_index + 1, column, mapping[0], mapping[1])
    return [found[key] for key in sorted(found)]


def apply_mutant(source: str, mutant: Mutant) -> str:
    lines = source.splitlines(keepends=True)
    line = lines[mutant.line - 1]
    assert line[mutant.column:mutant.column + len(mutant.original)] == mutant.original
    lines[mutant.line - 1] = (
        line[:mutant.column] + mutant.replacement + line[mutant.column + len(mutant.original):]
    )
    mutated = "".join(lines)
    compile(mutated, TARGET, "exec")
    return mutated


def run_campaign(limit: int = 12, timeout_seconds: int = 30) -> dict:
    source = (ROOT / TARGET).read_text(encoding="utf-8")
    all_mutants = collect_mutants(source)
    # Stratify across mutation rules before positional fill so the bounded
    # sample is not dominated by one early operator kind.
    buckets: dict[str, list[Mutant]] = {}
    for mutant in all_mutants:
        buckets.setdefault(mutant.rule, []).append(mutant)
    mutants: list[Mutant] = []
    while len(mutants) < limit and any(buckets.values()):
        for rule in sorted(buckets):
            if buckets[rule] and len(mutants) < limit:
                mutants.append(buckets[rule].pop(0))
    results: list[dict] = []
    for mutant in mutants:
        mutated = apply_mutant(source, mutant)
        with tempfile.TemporaryDirectory(prefix="crab-mutation-") as temporary:
            target_root = Path(temporary) / "src" / "copilot_rag_benchmark"
            shutil.copytree(ROOT / "src/copilot_rag_benchmark", target_root)
            (target_root / "metrics.py").write_text(mutated, encoding="utf-8")
            env = dict(os.environ)
            env["PYTHONPATH"] = str(Path(temporary) / "src")
            try:
                process = subprocess.run(
                    [sys.executable, "-m", "pytest", "-q", "-o", "addopts=", *TESTS],
                    cwd=ROOT, env=env, capture_output=True, text=True, timeout=timeout_seconds,
                )
                outcome = "survived" if process.returncode == 0 else "killed"
                excerpt = (process.stdout + process.stderr).strip().splitlines()[-3:]
            except subprocess.TimeoutExpired:
                outcome = "timeout"
                excerpt = [f"exceeded {timeout_seconds}s"]
            results.append({
                "id": mutant.id, "line": mutant.line, "column": mutant.column,
                "rule": mutant.rule, "original": mutant.original,
                "replacement": mutant.replacement, "outcome": outcome,
                "evidence_excerpt": excerpt,
            })
    killed = sum(1 for item in results if item["outcome"] == "killed")
    survived = sum(1 for item in results if item["outcome"] == "survived")
    return {
        "schema": "crab-metric-mutation-probe-v1",
        "target": TARGET,
        "test_command": ["python", "-m", "pytest", "-q", "-o", "addopts=", *TESTS],
        "candidate_mutants_in_target": len(all_mutants),
        "tested_mutants": len(results),
        "killed": killed, "survived": survived,
        "timed_out": sum(1 for item in results if item["outcome"] == "timeout"),
        "mutation_score": round(killed / len(results), 4) if results else None,
        "results": results,
        "limitations": [
            "Bounded deterministic sample of operator mutations in metrics.py; not exhaustive.",
            "Focused metric tests only; no coverage-guided fuzzing and no whole-project mutation score.",
            "Surviving mutants identify weak or untested arithmetic/comparison boundaries, not proof of defects.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=12)
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--output", help="Optional JSON report output path.")
    parser.add_argument("--json", action="store_true", help="Print JSON report.")
    args = parser.parse_args()
    report = run_campaign(limit=max(1, min(args.limit, 40)), timeout_seconds=args.timeout)
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
    if args.json:
        print(text, end="")
    else:
        print(
            f"Mutation probe: {report['killed']} killed, {report['survived']} survived, "
            f"{report['timed_out']} timed out of {report['tested_mutants']} tested "
            f"(score {report['mutation_score']})"
        )
        for item in report["results"]:
            if item["outcome"] != "killed":
                print(f"  {item['outcome'].upper():8} {item['id']} {item['original']!r}->{item['replacement']!r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
