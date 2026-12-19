# Output-parser mutation fuzz campaign — 2026-12-19

Command: `uv run python scripts/fuzz_output_parsers.py --cases 2000` (seed `20261219`). Machine-readable result: [FUZZ_CAMPAIGN_2026-12-19.json](FUZZ_CAMPAIGN_2026-12-19.json).

This bounded campaign targets two strict LLM output parsers: `parse_judge_response` and `parse_generated_answer`. It generates malformed text, random JSON structures and mutations of valid skeletons (missing/extra fields, wrong types, malformed punctuation). Contract: each case must either be accepted or raise its documented typed output error (`JudgeOutputError` / `LLMGenerationOutputError`); any raw `KeyError`, `TypeError`, validation leak or other unexpected exception fails the campaign.

## Observed result

| Parser | Accepted | Typed rejections | Unexpected exceptions |
|---|---:|---:|---:|
| Judge output | 3 | 1,997 | 0 |
| Generated-answer output | 18 | 1,982 | 0 |

2,000 shared mutated inputs were evaluated against both parsers in 0.022 s on the recorded Python environment. A separate regression invokes a 200-case subprocess run and fails if an unexpected exception escapes.

## Scope and limits

- This is deterministic **mutation-style input fuzzing**, not coverage-guided fuzzing and not a mutation-testing score. It gives no exhaustive parser-correctness or security proof.
- It covers only the two named output parsers with fixed IDs/evidence counts; it does not fuzz JSON import of datasets, API bodies, auth callbacks or native code.
- Mutations are seeded for reproducibility; the recorded counts are an observation for this seed, not a general failure-rate measure.
- RAG-ARCH-013 remains Partial: broader fuzzing campaigns (especially coverage-guided) and mutation testing are still open.
