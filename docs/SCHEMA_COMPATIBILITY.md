# Schema compatibility and migration policy

This page is the maintenance contract for persisted SQLite state and the versioned JSON contracts that cross a file or API boundary. It describes what the current build refuses rather than guessing at an incompatible layout.

## SQLite workspace store

`PRAGMA user_version` is the workspace schema authority. The current store version is `SQLITE_SCHEMA_VERSION = 5` in `workspace.py` (v2 added `run_leases` for cross-process execution ownership; v3 adds durable optional `api_idempotency` replay records; v4 adds the append-only `annotation_reviews` human-review ledger; v5 adds the append-only `judge_overrides` human-annotation ledger). `RunStore` calls `_prepare_store_schema` before running same-generation DDL or enabling WAL.

| Observed state | Behavior |
|---|---|
| `user_version = 0`, no objects other than SQLite internals | A fresh database: create the schema, stamp the current version and enable WAL. |
| `user_version = 0`, existing tables/views/indexes | Raise `ConfigError` naming the objects. Refuse to adopt an unversioned schema; do not stamp, create tables or guess at a migration. |
| `user_version = 5` (current) | Re-run idempotent `CREATE TABLE/INDEX IF NOT EXISTS` statements for this generation, then enable WAL. Existing rows are not rewritten. |
| `user_version = 4` (supported prior release) | Run the explicit additive v4→v5 migration in one transaction (create `judge_overrides` and its evaluation index), stamp version 5 and then enable WAL. Existing rows are preserved. A failed migration rolls back and leaves version 4 readable by its original build. |
| `user_version = 3` (supported prior release) | Run the explicit additive v3→v5 chain in one transaction (create `annotation_reviews`, `judge_overrides` and indexes), stamp version 5 and then enable WAL. Existing rows are preserved. A failed migration rolls back and leaves version 3 readable by its original build. |
| `user_version = 2` (supported prior release) | Run the explicit additive v2→v5 chain in one transaction (create `api_idempotency`, `annotation_reviews`, `judge_overrides` and indexes), stamp version 5 and then enable WAL. Existing rows are preserved. A failed migration rolls back and leaves version 2 readable by its original build. |
| `user_version = 1` (supported older release) | Run the explicit additive v1→v5 chain in one transaction (`run_leases`, `api_idempotency`, `annotation_reviews`, `judge_overrides` and indexes), stamp version 5 and then enable WAL. Existing runs/items/evaluations are preserved. A failed migration rolls back and leaves version 1 readable by its original build. |
| `user_version > 5` | Raise `ConfigError`: the database is newer than this build supports. Do not restamp it; upgrade the app instead. |
| negative `user_version` | Raise `ConfigError` for an invalid version. |
| positive version older than current | Run only an explicitly registered migration chain; an unregistered older version is refused rather than opened with guessed schema. |

The guard is in `src/copilot_rag_benchmark/store.py` and is covered by `tests/test_sqlite_schema_version.py` (G23). It is not a general repair tool: it does not run `PRAGMA integrity_check`, compare columns, restore backups, or validate every row. Operators should copy a workspace before an application upgrade.

`Workspace.initialize()` runs the store schema guard before writing `config.toml` or `.workspace.json`, so an unsupported database cannot cause those setup metadata files to be created. Directory creation still happens before the guard. The package-level `copilot_rag_benchmark.SCHEMA_VERSION` is an explicit re-export of `models.SCHEMA_VERSION`, not a second literal.

Fresh schema creation and current-generation DDL/repair run in an explicit `BEGIN IMMEDIATE … COMMIT` transaction (`_execute_schema_script`). The fresh `PRAGMA user_version = 5` stamp is inside that transaction, so a mid-script DDL error rolls back all partial objects instead of leaving an unversioned half-schema. A failed current-version reopen also rolls back any newly attempted table and leaves the version stamp unchanged before the error is re-raised. Persistent failures still surface to the caller; this is not automatic repair or retry. `tests/test_sqlite_schema_version.py` covers fresh-v5 initialization, existing-v5 reopen, additive v1/v2/v3/v4→v5 migrations preserving runs, atomic DDL rollback, unversioned refusal, negative and future-version refusal.

### Adding a SQLite migration

1. Stop every process writing the workspace and make a backup copy of the directory.
2. Bump `SQLITE_SCHEMA_VERSION`; add an explicit ordered migration transaction from the prior version, update `SCHEMA` for fresh installs, and register the migration in the guard (the v4→v5 `judge_overrides` addition is the worked example). Never rely on `CREATE TABLE IF NOT EXISTS` to add columns or change constraints.
3. Add tests that build a prior-version fixture with runs/items/evaluations, migrate it with data preserved, refuse an unsupported future version without restamping, and keep fresh initialization and WAL behavior intact.
4. Record the version bump and migration note in the changelog and scorecard. No automatic destructive migration or silent downgrade is allowed.

## Versioned JSON contracts

The current contract families use explicit `schema_version` fields. Contract model defaults apply when fields are omitted in the supported version; consumers reject explicitly unsupported versions rather than reinterpreting the payload.

| Contract | Current version | Enforcement |
|---|---|---|
| Dataset manifest (`DatasetManifest`) and canonical dataset bundle | `1.0` | `DatasetManifest.supported_schema_version` rejects other versions; the loader wraps failures in `DatasetValidationError`. Content SHA-256 and manifest provenance SHA-256 are checked separately; run config freezes both. `tests/test_dataset_schema_version.py` and `tests/test_hardening_regressions.py`. |
| Answer artifact document (`AnswerArtifactDocument`) | `1.0` | Strict schema and shape validators; unsupported version rejected before evaluation. |
| Stored LLM-judge evaluation and result payloads | `1.0` | Emitted with the judge prompt/evaluator/prompt version identity; read-only after storage. |
| Human-review calibration packet (`llm_judge_calibration_packet`) | `1.0` | `answers calibration-score` rejects an unknown schema version before scoring. |

Run configuration additionally records `metric_version` (current `2.0`) and `dataset_manifest_sha256`; explicit unsupported metric versions are rejected, and provenance mismatch fails closed on resume/analysis. Generated report, comparison and command-output objects embed provenance/identities where applicable but are outputs rather than accepted input contracts; they are not all revalidated on read. Contract changes require a version bump and a written migration note; never mutate an existing stored result in place. This policy does not claim bidirectional compatibility, a complete schema registry system or a JSON Schema publication.

### RunConfig.metrics removal (2026-12-19)

`RunConfig.metrics` was persisted but never affected evaluation. It is removed from the current model and JSON Schema. Legacy stored configs or JSON payloads containing `metrics` are accepted by a pre-validation compatibility step that strips the field before validation; current model dumps omit it. No stored rows are rewritten. Metric computation is unchanged: all evaluated metrics are always computed, and views may filter their presentation.

## Evidence

The guard and policy were added in the 2026-12-19 schema-compatibility review. `tests/test_sqlite_schema_version.py` covers fresh/current/unversioned/future versions; `tests/test_dataset_schema_version.py` covers manifest default, direct rejection and the loader path. Gate G23 runs both suites. See [ARCHITECTURE.md](ARCHITECTURE.md) and [QUALITY_SCORECARD.md](QUALITY_SCORECARD.md).
