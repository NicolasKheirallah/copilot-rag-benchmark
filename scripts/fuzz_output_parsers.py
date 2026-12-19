#!/usr/bin/env python3
"""Deterministic mutation fuzz campaign for LLM output parser failure contracts."""

from __future__ import annotations

import argparse
import copy
import json
import platform
import random
import time
from pathlib import Path
from typing import Any

from copilot_rag_benchmark.llm_answer_generation import LLMGenerationOutputError, parse_generated_answer
from copilot_rag_benchmark.llm_judge import JudgeOutputError, parse_judge_response

JUDGE_SKELETON = {
    "claims": [{"claim_id": "c1", "verdict": "supported", "evidence_ids": ["E1"], "reason": "fixture"}],
    "answer_relevance": {"ordinal": 4, "reason": "fixture"},
}
GENERATOR_SKELETON = {
    "status": "answered",
    "answer_text": "Answer",
    "claims": [{"text": "Claim", "citations": [{"hit_rank": 1, "quote": "Evidence"}]}],
}


def random_json(rng: random.Random, depth: int = 0) -> Any:
    choices = [None, True, False, rng.randint(-3, 50), rng.random(), "" if rng.random() < 0.4 else "x" * rng.randint(1, 8)]
    if depth >= 3:
        return rng.choice(choices)
    kind = rng.randrange(7)
    if kind < 4:
        return rng.choice(choices)
    if kind == 4:
        return [random_json(rng, depth + 1) for _ in range(rng.randrange(0, 4))]
    return {rng.choice(["claims", "answer", "verdict", "x", "evidence_ids", "ordinal", "requested_action"])
            : random_json(rng, depth + 1) for _ in range(rng.randrange(0, 4))}


def mutate(rng: random.Random, value: Any, depth: int = 0) -> Any:
    if rng.random() < 0.25 or depth > 4:
        return random_json(rng, depth)
    if isinstance(value, dict):
        changed = copy.deepcopy(value)
        if changed and rng.random() < 0.3:
            changed.pop(rng.choice(sorted(changed)), None)
        extras = ["extra", "tool_calls", "confidence", "score"]
        if rng.random() < 0.3:
            changed[rng.choice(extras)] = random_json(rng, depth + 2)
        if changed:
            key = rng.choice(sorted(changed))
            changed[key] = mutate(rng, changed[key], depth + 1)
        return changed
    if isinstance(value, list):
        changed = copy.deepcopy(value)
        if changed and rng.random() < 0.3:
            changed.pop(rng.randrange(len(changed)))
        if changed:
            index = rng.randrange(len(changed))
            changed[index] = mutate(rng, changed[index], depth + 1)
        return changed
    return random_json(rng, depth)


def run(cases: int, seed: int) -> dict[str, Any]:
    rng = random.Random(seed)
    stats = {
        "seed": seed,
        "parser_cases": cases,
        "judge": {"accepted": 0, "typed_rejections": 0, "unexpected_exceptions": []},
        "generator": {"accepted": 0, "typed_rejections": 0, "unexpected_exceptions": []},
    }
    start = time.monotonic()
    for index in range(cases):
        skeleton = rng.choice([JUDGE_SKELETON, GENERATOR_SKELETON])
        if rng.random() < 0.35:
            text = json.dumps(random_json(rng)).replace("true", rng.choice(["true", "True"]), 1)
        elif rng.random() < 0.25:
            text = "".join(rng.choice("{}[]:\"',<>|\\\n abc123") for _ in range(rng.randint(0, 80)))
        else:
            text = json.dumps(mutate(rng, skeleton))
        try:
            parse_judge_response(text, claim_ids=["c1"], evidence_ids=["E1"])
            stats["judge"]["accepted"] += 1
        except JudgeOutputError:
            stats["judge"]["typed_rejections"] += 1
        except Exception as exc:  # record, then fail the campaign below
            stats["judge"]["unexpected_exceptions"].append(
                {"case": index, "type": type(exc).__name__, "message": str(exc)[:200]}
            )
        try:
            parse_generated_answer(text, evidence_count=3)
            stats["generator"]["accepted"] += 1
        except LLMGenerationOutputError:
            stats["generator"]["typed_rejections"] += 1
        except Exception as exc:
            stats["generator"]["unexpected_exceptions"].append(
                {"case": index, "type": type(exc).__name__, "message": str(exc)[:200]}
            )
    stats["elapsed_seconds"] = round(time.monotonic() - start, 3)
    stats["python"] = platform.python_version()
    stats["unexpected_exception_count"] = len(stats["judge"]["unexpected_exceptions"]) + len(
        stats["generator"]["unexpected_exceptions"]
    )
    stats["contract"] = "Only accepted payloads or typed output errors are allowed; no raw parser exceptions."
    return stats


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=20261219)
    parser.add_argument("--output", default="test-artifacts/FUZZ_CAMPAIGN_2026-12-19.json")
    args = parser.parse_args()
    if args.cases < 1:
        raise SystemExit("--cases must be positive")
    result = run(args.cases, args.seed)
    destination = Path(__file__).resolve().parents[1] / args.output
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("parser_cases", "seed", "unexpected_exception_count", "elapsed_seconds")}))
    return 1 if result["unexpected_exception_count"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
