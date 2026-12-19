# CI automation: reusable regression-gate action and scheduled template

## Reusable action

`.github/actions/regression-gate/action.yml` is a composite action (no third-party action code inside it). After caller checkout and `uv sync --extra dev`, call it with an existing workspace containing both runs:

```yaml
- uses: ./.github/actions/regression-gate
  with:
    workspace: .copilot-rag-benchmark
    baseline-run: ${{ env.BASELINE_RUN }}
    baseline-provider: local-bm25
    candidate-run: ${{ env.CANDIDATE_RUN }}
    candidate-provider: local-hybrid
    gate-metric: ndcg@5
    max-drop: "0.02"
```

It invokes the same `compare --fail-on-regression --require-gate-evidence` CLI gate and always uses JSON/JUnit/SARIF outputs from that one decision. Inputs travel through environment variables, not shell interpolation. Outputs are `junit-path`, `sarif-path`, `json-path` under `$RUNNER_TEMP/copilot-rag-benchmark-regression-gate/`. A detected regression or non-conclusive gate preserves CLI exit status 5. `max-drop` is in metric units; choose metric/tolerance before seeing candidate results.

## Scheduled regression workflow template

`examples/github-actions/scheduled-regression-gate.yml` is a template, not an active workflow. Copy it to `.github/workflows/` and adapt the candidate run command to your deployed provider configuration. Required repository variables:

- `COPILOT_RAG_BASELINE_ARTIFACT_RUN_ID`: workflow run holding artifact `copilot-rag-benchmark-baseline`.
- `COPILOT_RAG_BASELINE_RUN_ID`: baseline run id inside that downloaded workspace.

The template uses `actions/checkout`, `astral-sh/setup-uv`, `gh run download` and `actions/upload-artifact`, all pinned only by mutable version tags in this template (pin to commit SHAs in a production workflow). It emits `copilot-rag-benchmark-gate-evidence`. The template uses the deterministic local providers for fixture CI; production schedules must configure their real providers and same frozen dataset/K.

## Evidence and limits

`actionlint` succeeded for the existing CI workflow and template; YAML parsing and a structural test check action inputs/outputs/step composition. This evidence is static. No workflow has run on GitHub from this local repository, and scheduled live-provider CI is not validated. See `docs/REGRESSION_GATING.md` for gate interpretation; `warning` SARIF / `<error>` JUnit are not passes.
