#!/usr/bin/env python3
"""Bounded coverage-guided parser fuzz campaign using Python line tracing."""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fuzz_output_parsers import GENERATOR_SKELETON, JUDGE_SKELETON, mutate, random_json  # noqa: E402

from copilot_rag_benchmark import llm_answer_generation, llm_judge  # noqa: E402


def text_mutation(rng: random.Random, text: str) -> str:
    chars = list(text)
    operation = rng.randrange(4)
    if operation == 0 or not chars:
        index = rng.randrange(len(chars) + 1)
        chars[index:index] = list(rng.choice(["}", "]", '"', ",", "<|", "[INST]", "\\", "\n", "extra"]))
    elif operation == 1:
        chars.pop(rng.randrange(len(chars)))
    elif operation == 2:
        chars[rng.randrange(len(chars))] = rng.choice("{}[]:\"',<>|\\\n abc123")
    else:
        index = rng.randrange(len(chars))
        chars[index:index] = chars[index:index + rng.randrange(1, 6)]
    return "".join(chars)[:2000]


def mutate_input(rng: random.Random, parent: str) -> str:
    if rng.random() < 0.2:
        return json.dumps(random_json(rng))
    if rng.random() < 0.65:
        try:
            value = json.loads(parent)
        except json.JSONDecodeError:
            return text_mutation(rng, parent)
        return json.dumps(mutate(rng, value))
    return text_mutation(rng, parent)


def _evaluate(text: str, module_files: set[str]) -> tuple[dict[str, int], list[dict[str, Any]], set[int]]:
    lines: set[int] = set()

    def tracer(frame: Any, event: str, arg: Any) -> Any:
        if event == "line" and frame.f_code.co_filename in module_files:
            lines.add(frame.f_lineno)
        return tracer

    counts = {"judge_accepted": 0, "judge_typed_rejections": 0, "generator_accepted": 0, "generator_typed_rejections": 0}
    unexpected: list[dict[str, Any]] = []
    previous = sys.gettrace()
    sys.settrace(tracer)
    try:
        try:
            llm_judge.parse_judge_response(text, claim_ids=["c1"], evidence_ids=["E1"])
            counts["judge_accepted"] += 1
        except llm_judge.JudgeOutputError:
            counts["judge_typed_rejections"] += 1
        except Exception as exc:
            unexpected.append({"parser": "judge", "type": type(exc).__name__, "message": str(exc)[:200]})
        try:
            llm_answer_generation.parse_generated_answer(text, evidence_count=3)
            counts["generator_accepted"] += 1
        except llm_answer_generation.LLMGenerationOutputError:
            counts["generator_typed_rejections"] += 1
        except Exception as exc:
            unexpected.append({"parser": "generator", "type": type(exc).__name__, "message": str(exc)[:200]})
    finally:
        sys.settrace(previous)
    return counts, unexpected, lines


def run_guided(iterations: int, seed: int) -> dict[str, Any]:
    started = time.monotonic()
    rng = random.Random(seed)
    module_files = {
        str(Path(llm_judge.__file__).resolve()),
        str(Path(llm_answer_generation.__file__).resolve()),
    }
    seeds = [
        "", "{}", "[]", "not json", json.dumps(JUDGE_SKELETON), json.dumps(GENERATOR_SKELETON),
        json.dumps({"claims": [], "answer_relevance": {"ordinal": 0}}),
        json.dumps({"status": "abstained", "answer_text": "", "claims": []}),
    ]
    corpus: list[str] = []
    baseline_lines: set[int] = set()
    seen_signatures: set[tuple[int, ...]] = set()
    for text in seeds:
        counts, unexpected, lines = _evaluate(text, module_files)
        assert not unexpected
        baseline_lines.update(lines)
        seen_signatures.add(tuple(counts[key] for key in sorted(counts)))
        corpus.append(text)
    covered_lines = set(baseline_lines)
    totals = {"judge_accepted": 0, "judge_typed_rejections": 0, "generator_accepted": 0, "generator_typed_rejections": 0}
    unexpected_all: list[dict[str, Any]] = []
    new_line_events = 0
    new_line_iterations: list[int] = []
    new_signature_events = 0
    generated = 0
    for iteration in range(1, iterations + 1):
        parent = rng.choice(corpus)
        text = mutate_input(rng, parent)
        generated += 1
        counts, unexpected, lines = _evaluate(text, module_files)
        unexpected_all.extend(unexpected)
        for key, value in counts.items():
            totals[key] += value
        fresh = lines - covered_lines
        signature = tuple(counts[key] for key in sorted(counts))
        interesting = bool(fresh)
        if fresh:
            new_line_events += 1
            new_line_iterations.append(iteration)
            covered_lines.update(fresh)
        if signature not in seen_signatures:
            seen_signatures.add(signature)
            new_signature_events += 1
            interesting = True
        if interesting and text not in corpus and len(corpus) < 256:
            corpus.append(text)
    return {
        "schema": "crab-coverage-guided-parser-fuzz-v1",
        "seed": seed,
        "iterations_requested": iterations,
        "cases_executed": generated,
        "baseline_covered_lines": len(baseline_lines),
        "final_covered_lines": len(covered_lines),
        "new_covered_lines": len(covered_lines - baseline_lines),
        "iterations_with_new_lines": new_line_events,
        "new_coverage_iterations": new_line_iterations[:50],
        "new_outcome_signatures": new_signature_events,
        "corpus_size": len(corpus),
        "judge_accepted": totals["judge_accepted"],
        "judge_typed_rejections": totals["judge_typed_rejections"],
        "generator_accepted": totals["generator_accepted"],
        "generator_typed_rejections": totals["generator_typed_rejections"],
        "unexpected_exception_count": len(unexpected_all),
        "unexpected_exceptions": unexpected_all[:20],
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "feedback": "Python line coverage in llm_judge/llm_answer_generation parsers plus accepted/rejected outcome signatures; inputs that add coverage/signatures join the corpus.",
        "limitations": [
            "Bounded parser-only campaign, not whole-project branch coverage or sanitizer fuzzing.",
            "Line tracing feedback with deterministic PRNG; no claim of exhaustive input-space coverage.",
            "Only accepted payloads or typed parser errors are permitted; unexpected exceptions fail the campaign.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iterations", type=int, default=400)
    parser.add_argument("--seed", type=int, default=20261219)
    parser.add_argument("--output", default="test-artifacts/GUIDED_FUZZ_CAMPAIGN_2026-12-19.json")
    args = parser.parse_args()
    if args.iterations < 1:
        raise SystemExit("--iterations must be positive")
    report = run_guided(args.iterations, args.seed)
    destination = Path(__file__).resolve().parents[1] / args.output
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in (
        "cases_executed", "baseline_covered_lines", "final_covered_lines",
        "corpus_size", "unexpected_exception_count", "elapsed_seconds",
    )}))
    return 1 if report["unexpected_exception_count"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
