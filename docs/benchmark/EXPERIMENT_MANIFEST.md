# Experiment lineage manifest

`copilot-rag-benchmark experiment-export RUN_ID [RUN_ID ...] --output manifest.json` writes a portable, **unsigned** lineage record (`copilot-rag-benchmark-experiment-manifest-v1`). It links one or more runs to the frozen dataset, environment, provider settings, comparability result, aggregate totals, evaluator references and a reduced report-snapshot digest.

Each run entry includes: run identity/status/timestamps; captured environment/version/git commit; redacted provider config with notes omitted; dataset id/version/content SHA and manifest SHA/source/license/synthetic flag; comparability status/rankings; totals; answer/judge evaluation ids with evaluator id/version/kind/prompt version, answers SHA and summary; and `report_snapshot_sha256` over canonical reduced run detail (queries omitted). `dataset_groups` links runs that share dataset id/version/content digest.

Limits: the manifest is not signed or attested; `manifest_sha256` over the canonical content without timestamp is only an accidental-edit check. It excludes raw provider responses, raw answers, provider secrets and run notes. The report digest covers the reduced run snapshot locally, not external provider state or guarantee equivalence. Evaluator metadata does not make uncalibrated judge estimates ground truth.
