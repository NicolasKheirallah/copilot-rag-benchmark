"""SQLite persistence for benchmark state and checkpointed query results."""

from __future__ import annotations

import json
import secrets
import sqlite3
import threading
from collections.abc import Iterator, Mapping
from contextlib import contextmanager, suppress
from datetime import UTC, datetime, timedelta
from typing import Any

from .errors import ConfigError, NotFoundError, RunStateError
from .models import (
    AnnotationReview,
    BenchmarkRunRecord,
    EnvironmentSnapshot,
    ErrorRecord,
    JudgeOverride,
    QueryEvaluation,
    RetrievalResponse,
    RunConfig,
    utcnow,
)
from .util import new_id, parse_utc, utc_now_iso
from .workspace import SQLITE_SCHEMA_VERSION, Workspace

IDEMPOTENCY_CLAIM_TTL_SECONDS = 15 * 60
ACTIVE_STATUSES = {"pending", "running", "paused", "cancelling"}
TERMINAL_STATUSES = {"cancelled", "completed", "completed_with_errors", "failed"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    config_json TEXT NOT NULL,
    environment_json TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT,
    updated_at TEXT NOT NULL,
    notes TEXT
);
CREATE INDEX IF NOT EXISTS idx_runs_created_at ON runs(created_at DESC);
CREATE TABLE IF NOT EXISTS run_items (
    run_id TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    query_id TEXT NOT NULL,
    provider_id TEXT NOT NULL,
    ordinal INTEGER NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('pending','running','completed','failed','cancelled')),
    attempts INTEGER NOT NULL DEFAULT 0,
    started_at TEXT,
    finished_at TEXT,
    latency_ms REAL,
    response_json TEXT,
    evaluation_json TEXT,
    error_json TEXT,
    PRIMARY KEY (run_id, query_id, provider_id)
);
CREATE INDEX IF NOT EXISTS idx_run_items_state ON run_items(run_id, status, ordinal);
CREATE INDEX IF NOT EXISTS idx_run_items_pending_provider
    ON run_items(run_id, status, provider_id, ordinal);
CREATE TABLE IF NOT EXISTS run_events (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    at TEXT NOT NULL,
    kind TEXT NOT NULL,
    payload_json TEXT
);
CREATE INDEX IF NOT EXISTS idx_run_events_run ON run_events(run_id, seq);
CREATE TABLE IF NOT EXISTS run_leases (
    run_id TEXT PRIMARY KEY REFERENCES runs(id) ON DELETE CASCADE,
    owner_id TEXT NOT NULL,
    acquired_at TEXT NOT NULL,
    heartbeat_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS answer_evaluations (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    provider_id TEXT NOT NULL,
    evaluator_id TEXT NOT NULL,
    evaluator_version TEXT NOT NULL,
    answers_sha256 TEXT NOT NULL,
    created_at TEXT NOT NULL,
    result_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_answer_evaluations_run ON answer_evaluations(run_id, created_at DESC);
CREATE TABLE IF NOT EXISTS judge_evaluations (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    provider_id TEXT NOT NULL,
    evaluator_id TEXT NOT NULL,
    evaluator_version TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    judge_model TEXT NOT NULL,
    answers_sha256 TEXT NOT NULL,
    created_at TEXT NOT NULL,
    result_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_judge_evaluations_run ON judge_evaluations(run_id, created_at DESC);
CREATE TABLE IF NOT EXISTS api_idempotency (
    scope TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_sha256 TEXT NOT NULL,
    response_status INTEGER NOT NULL,
    response_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (scope, idempotency_key)
);
CREATE TABLE IF NOT EXISTS annotation_reviews (
    id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL,
    dataset_version TEXT NOT NULL,
    dataset_sha256 TEXT NOT NULL,
    target_type TEXT NOT NULL CHECK (target_type IN ('query', 'judgment')),
    query_id TEXT NOT NULL,
    document_id TEXT,
    target_sha256 TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action IN ('accept', 'edit', 'reject')),
    reviewer TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    before_json TEXT NOT NULL,
    after_json TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_annotation_reviews_dataset
    ON annotation_reviews(dataset_id, dataset_version, created_at, id);
CREATE TABLE IF NOT EXISTS judge_overrides (
    id TEXT PRIMARY KEY,
    judge_evaluation_id TEXT NOT NULL REFERENCES judge_evaluations(id) ON DELETE CASCADE,
    run_id TEXT NOT NULL,
    query_id TEXT NOT NULL,
    reviewer TEXT NOT NULL,
    decision TEXT NOT NULL CHECK (decision IN ('confirm', 'override')),
    faithfulness REAL,
    answer_relevance REAL,
    rationale TEXT NOT NULL,
    original_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_judge_overrides_eval
    ON judge_overrides(judge_evaluation_id, created_at, id);
"""


def _execute_schema_script(connection: sqlite3.Connection, *, stamp_version: bool) -> None:
    """Run generation DDL atomically so a failed script cannot leave half-tables."""

    script = "BEGIN IMMEDIATE;\n" + SCHEMA
    if stamp_version:
        script += f"\nPRAGMA user_version = {SQLITE_SCHEMA_VERSION};\n"
    script += "COMMIT;\n"
    try:
        connection.executescript(script)
    except Exception:
        if connection.in_transaction:
            connection.rollback()
        raise


def _prepare_store_schema(connection: sqlite3.Connection) -> None:
    """Adopt a fresh database, or open exactly the schema version this build owns.

    SQLite ``user_version`` is the workspace schema authority. An existing
    database with no version stamp is not guessed at; a database from a newer
    app is never silently restamped or opened with this build's tables. When
    SQLITE_SCHEMA_VERSION is bumped, add an explicit, tested migration here
    before allowing that version through.
    """

    row = connection.execute("PRAGMA user_version").fetchone()
    version = int(row[0]) if row is not None else 0
    if version > SQLITE_SCHEMA_VERSION:
        raise ConfigError(
            f"Workspace database schema version {version} is newer than this build supports "
            f"({SQLITE_SCHEMA_VERSION}). Upgrade Copilot RAG Benchmark instead of opening it "
            "with an older version; the database was not restamped."
        )
    if version < 0:
        raise ConfigError(
            f"Workspace database has an invalid schema version ({version}); refusing to open it."
        )
    if version == 0:
        objects = connection.execute(
            "SELECT name, type FROM sqlite_master "
            "WHERE name NOT LIKE 'sqlite_%' ORDER BY type, name"
        ).fetchall()
        if objects:
            names = ", ".join(f"{row['type']} {row['name']}" for row in objects[:8])
            raise ConfigError(
                "Workspace database has existing objects but no schema version stamp "
                f"(PRAGMA user_version=0): {names}. Refusing to adopt an unversioned schema; "
                "back up the workspace and create a fresh workspace or recover it with the "
                "build that created it."
            )
        _execute_schema_script(connection, stamp_version=True)
        return
    if version in {1, 2, 3, 4}:
        # Explicit additive migration chain. v1 adds cross-process leases;
        # v1/v2 add the durable optional Idempotency-Key registry; v1–v3 add
        # the append-only human annotation-review ledger. Runs, items and
        # evaluations are untouched; the stamp changes in the same transaction.
        additions = ""
        if version == 1:
            additions += (
                "CREATE TABLE IF NOT EXISTS run_leases (\n"
                "    run_id TEXT PRIMARY KEY REFERENCES runs(id) ON DELETE CASCADE,\n"
                "    owner_id TEXT NOT NULL,\n"
                "    acquired_at TEXT NOT NULL,\n"
                "    heartbeat_at TEXT NOT NULL,\n"
                "    expires_at TEXT NOT NULL\n"
                ");\n"
            )
        if version <= 2:
            additions += (
                "CREATE TABLE IF NOT EXISTS api_idempotency (\n"
                "    scope TEXT NOT NULL,\n"
                "    idempotency_key TEXT NOT NULL,\n"
                "    request_sha256 TEXT NOT NULL,\n"
                "    response_status INTEGER NOT NULL,\n"
                "    response_json TEXT NOT NULL,\n"
                "    created_at TEXT NOT NULL,\n"
                "    PRIMARY KEY (scope, idempotency_key)\n"
                ");\n"
            )
        if version <= 3:
            additions += (
            "CREATE TABLE IF NOT EXISTS annotation_reviews (\n"
            "    id TEXT PRIMARY KEY,\n"
            "    dataset_id TEXT NOT NULL,\n"
            "    dataset_version TEXT NOT NULL,\n"
            "    dataset_sha256 TEXT NOT NULL,\n"
            "    target_type TEXT NOT NULL CHECK (target_type IN ('query', 'judgment')),\n"
            "    query_id TEXT NOT NULL,\n"
            "    document_id TEXT,\n"
            "    target_sha256 TEXT NOT NULL,\n"
            "    action TEXT NOT NULL CHECK (action IN ('accept', 'edit', 'reject')),\n"
            "    reviewer TEXT NOT NULL,\n"
            "    note TEXT NOT NULL DEFAULT '',\n"
            "    before_json TEXT NOT NULL,\n"
            "    after_json TEXT,\n"
            "    created_at TEXT NOT NULL\n"
            ");\n"
            "CREATE INDEX IF NOT EXISTS idx_annotation_reviews_dataset\n"
            "    ON annotation_reviews(dataset_id, dataset_version, created_at, id);\n"
        )
        additions += (
            "CREATE TABLE IF NOT EXISTS judge_overrides (\n"
            "    id TEXT PRIMARY KEY,\n"
            "    judge_evaluation_id TEXT NOT NULL REFERENCES judge_evaluations(id) ON DELETE CASCADE,\n"
            "    run_id TEXT NOT NULL,\n"
            "    query_id TEXT NOT NULL,\n"
            "    reviewer TEXT NOT NULL,\n"
            "    decision TEXT NOT NULL CHECK (decision IN ('confirm', 'override')),\n"
            "    faithfulness REAL,\n"
            "    answer_relevance REAL,\n"
            "    rationale TEXT NOT NULL,\n"
            "    original_json TEXT NOT NULL,\n"
            "    created_at TEXT NOT NULL\n"
            ");\n"
            "CREATE INDEX IF NOT EXISTS idx_judge_overrides_eval\n"
            "    ON judge_overrides(judge_evaluation_id, created_at, id);\n"
        )
        script = (
            "BEGIN IMMEDIATE;\n" + additions
            + f"PRAGMA user_version = {SQLITE_SCHEMA_VERSION};\nCOMMIT;\n"
        )
        try:
            connection.executescript(script)
        except Exception:
            if connection.in_transaction:
                connection.rollback()
            raise
        return
    if version != SQLITE_SCHEMA_VERSION:
        raise ConfigError(
            f"Workspace database schema version {version} is not supported by this build's "
            f"{SQLITE_SCHEMA_VERSION}, and no migration is registered for it; refusing to open it."
        )
    # Current generation: re-run idempotent CREATE statements without changing
    # the version stamp.
    _execute_schema_script(connection, stamp_version=False)


def _run_record(row: sqlite3.Row | None) -> BenchmarkRunRecord | None:
    if row is None:
        return None
    return BenchmarkRunRecord(
        id=row["id"],
        config=RunConfig.model_validate_json(row["config_json"]),
        environment=EnvironmentSnapshot.model_validate_json(row["environment_json"]),
        status=row["status"],
        created_at=parse_utc(row["created_at"]),
        started_at=parse_utc(row["started_at"]) if row["started_at"] else None,
        finished_at=parse_utc(row["finished_at"]) if row["finished_at"] else None,
        updated_at=parse_utc(row["updated_at"]),
        notes=row["notes"],
    )


class RunStore:
    """Thread-safe local persistence.

    One connection protected by a re-entrant lock keeps state transitions
    serializable. SQLite WAL mode allows a running benchmark and the local API
    to coexist in separate processes.
    """

    def __init__(self, workspace: Workspace) -> None:
        self.workspace = workspace
        self.workspace.root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._connection = sqlite3.connect(
            workspace.database_path,
            check_same_thread=False,
            timeout=15,
        )
        self._connection.row_factory = sqlite3.Row
        try:
            with self._lock:
                self._connection.execute("PRAGMA foreign_keys = ON")
                _prepare_store_schema(self._connection)
                self._connection.execute("PRAGMA journal_mode = WAL")
                self._connection.commit()
        except Exception:
            self._connection.close()
            raise

    def close(self) -> None:
        with self._lock, suppress(sqlite3.Error):
            self._connection.close()

    def __enter__(self) -> RunStore:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            try:
                yield self._connection
                self._connection.commit()
            except BaseException:
                self._connection.rollback()
                raise

    @contextmanager
    def immediate_transaction(self) -> Iterator[sqlite3.Connection]:
        """Cross-process write lock for state-machine transitions and leases."""

        with self._lock:
            if self._connection.in_transaction:
                raise RunStateError("Nested immediate transaction is not supported.")
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                yield self._connection
                self._connection.commit()
            except BaseException:
                self._connection.rollback()
                raise

    def _event(self, connection: sqlite3.Connection, run_id: str, kind: str, payload: dict[str, Any] | None = None) -> None:
        connection.execute(
            "INSERT INTO run_events(run_id, at, kind, payload_json) VALUES (?, ?, ?, ?)",
            (run_id, utc_now_iso(), kind, json.dumps(payload, ensure_ascii=False) if payload else None),
        )

    def create_run(
        self,
        run_id: str,
        config: RunConfig,
        environment: EnvironmentSnapshot,
        *,
        pairs: list[tuple[str, str]],
        initial_status: str = "pending",
    ) -> BenchmarkRunRecord:
        now = utc_now_iso()
        with self.transaction() as connection:
            connection.execute(
                """
                INSERT INTO runs(id, name, config_json, environment_json, status, created_at, updated_at, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    config.name,
                    config.model_dump_json(),
                    environment.model_dump_json(),
                    initial_status,
                    now,
                    now,
                    config.notes,
                ),
            )
            connection.executemany(
                """
                INSERT INTO run_items(run_id, query_id, provider_id, ordinal, status)
                VALUES (?, ?, ?, ?, 'pending')
                """,
                [(run_id, query_id, provider_id, index) for index, (query_id, provider_id) in enumerate(pairs)],
            )
            self._event(connection, run_id, "created", {"items": len(pairs)})
        record = self.get_run(run_id)
        assert record is not None
        return record

    def get_run(self, run_id: str) -> BenchmarkRunRecord | None:
        with self._lock:
            row = self._connection.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        return _run_record(row)

    def require_run(self, run_id: str) -> BenchmarkRunRecord:
        record = self.get_run(run_id)
        if record is None:
            raise NotFoundError(f"Benchmark run not found: {run_id}")
        return record

    def get_idempotency_response(self, scope: str, key: str) -> tuple[str, int, dict[str, Any]] | None:
        """Return a completed (request_sha256, response_status, response), if stored."""

        with self._lock:
            row = self._connection.execute(
                "SELECT request_sha256, response_status, response_json FROM api_idempotency "
                "WHERE scope = ? AND idempotency_key = ? AND response_status > 0",
                (scope, key),
            ).fetchone()
        if row is None:
            return None
        return str(row["request_sha256"]), int(row["response_status"]), json.loads(row["response_json"])

    def create_annotation_review(self, review: AnnotationReview) -> AnnotationReview:
        """Append one immutable human decision; existing rows are never updated."""

        with self.immediate_transaction() as connection:
            connection.execute(
                """
                INSERT INTO annotation_reviews(
                    id, dataset_id, dataset_version, dataset_sha256, target_type,
                    query_id, document_id, target_sha256, action, reviewer, note,
                    before_json, after_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    review.id,
                    review.dataset_id,
                    review.dataset_version,
                    review.dataset_sha256,
                    review.target_type,
                    review.query_id,
                    review.document_id,
                    review.target_sha256,
                    review.action,
                    review.reviewer,
                    review.note,
                    json.dumps(review.before, ensure_ascii=False, sort_keys=True),
                    json.dumps(review.after, ensure_ascii=False, sort_keys=True)
                    if review.after is not None
                    else None,
                    review.created_at.isoformat(),
                ),
            )
        return review

    def list_annotation_reviews(self, dataset_id: str, dataset_version: str) -> list[AnnotationReview]:
        with self._lock:
            rows = self._connection.execute(
                """
                SELECT * FROM annotation_reviews
                WHERE dataset_id = ? AND dataset_version = ?
                ORDER BY created_at ASC, id ASC
                """,
                (dataset_id, dataset_version),
            ).fetchall()
        return [
            AnnotationReview(
                id=row["id"],
                dataset_id=row["dataset_id"],
                dataset_version=row["dataset_version"],
                dataset_sha256=row["dataset_sha256"],
                target_type=row["target_type"],
                query_id=row["query_id"],
                document_id=row["document_id"],
                target_sha256=row["target_sha256"],
                action=row["action"],
                reviewer=row["reviewer"],
                note=row["note"],
                before=json.loads(row["before_json"]),
                after=json.loads(row["after_json"]) if row["after_json"] else None,
                created_at=parse_utc(row["created_at"]),
            )
            for row in rows
        ]

    def create_judge_override(self, override: JudgeOverride) -> JudgeOverride:
        """Append one human annotation; stored judge evaluation rows are never updated."""

        with self.immediate_transaction() as connection:
            connection.execute(
                """
                INSERT INTO judge_overrides(
                    id, judge_evaluation_id, run_id, query_id, reviewer, decision,
                    faithfulness, answer_relevance, rationale, original_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    override.id,
                    override.judge_evaluation_id,
                    override.run_id,
                    override.query_id,
                    override.reviewer,
                    override.decision,
                    override.faithfulness,
                    override.answer_relevance,
                    override.rationale,
                    json.dumps(override.original_snapshot, ensure_ascii=False, sort_keys=True),
                    override.created_at.isoformat(),
                ),
            )
        return override

    def list_judge_overrides(self, evaluation_id: str) -> list[JudgeOverride]:
        with self._lock:
            rows = self._connection.execute(
                """
                SELECT * FROM judge_overrides
                WHERE judge_evaluation_id = ?
                ORDER BY created_at ASC, id ASC
                """,
                (evaluation_id,),
            ).fetchall()
        return [
            JudgeOverride(
                id=row["id"],
                judge_evaluation_id=row["judge_evaluation_id"],
                run_id=row["run_id"],
                query_id=row["query_id"],
                reviewer=row["reviewer"],
                decision=row["decision"],
                faithfulness=row["faithfulness"],
                answer_relevance=row["answer_relevance"],
                rationale=row["rationale"],
                original_snapshot=json.loads(row["original_json"]),
                created_at=parse_utc(row["created_at"]),
            )
            for row in rows
        ]
    def claim_idempotency_request(
        self, scope: str, key: str, request_sha256: str, *, now: datetime | None = None
    ) -> tuple[str, str | None]:
        """Atomically claim a key; return (outcome, owner_token).

        BEGIN IMMEDIATE takes SQLite's write lock, so two server processes
        sharing a workspace cannot both reserve the same key. Pending rows carry
        an ownership token in response_json. After IDEMPOTENCY_CLAIM_TTL_SECONDS
        a stale pending claim is reclaimable; the token prevents its old owner
        from completing or releasing the reclaimed row.
        """

        claim_token = secrets.token_hex(16)
        current = now or datetime.now(UTC)
        with self.immediate_transaction() as connection:
            row = connection.execute(
                "SELECT request_sha256, response_status, created_at FROM api_idempotency "
                "WHERE scope = ? AND idempotency_key = ?",
                (scope, key),
            ).fetchone()
            if row is None:
                connection.execute(
                    "INSERT INTO api_idempotency(scope, idempotency_key, request_sha256, "
                    "response_status, response_json, created_at) VALUES (?, ?, ?, 0, ?, ?)",
                    (scope, key, request_sha256, claim_token, current.isoformat()),
                )
                return "claimed", claim_token
            if str(row["request_sha256"]) != request_sha256:
                return "conflict", None
            if int(row["response_status"]) > 0:
                return "replay", None
            age_seconds = (current - parse_utc(str(row["created_at"]))).total_seconds()
            if age_seconds >= IDEMPOTENCY_CLAIM_TTL_SECONDS:
                connection.execute(
                    "UPDATE api_idempotency SET response_json = ?, created_at = ? "
                    "WHERE scope = ? AND idempotency_key = ? AND response_status = 0 "
                    "AND request_sha256 = ?",
                    (claim_token, current.isoformat(), scope, key, request_sha256),
                )
                return "claimed", claim_token
            return "in_progress", None

    def complete_idempotency_request(
        self,
        scope: str,
        key: str,
        request_sha256: str,
        claim_token: str,
        response_status: int,
        response: dict[str, Any],
    ) -> None:
        """Atomically turn this owner's pending claim into a replayable response."""

        with self.transaction() as connection:
            cursor = connection.execute(
                "UPDATE api_idempotency SET response_status = ?, response_json = ? "
                "WHERE scope = ? AND idempotency_key = ? AND request_sha256 = ? "
                "AND response_status = 0 AND response_json = ?",
                (
                    response_status,
                    json.dumps(response, ensure_ascii=False, allow_nan=False),
                    scope,
                    key,
                    request_sha256,
                    claim_token,
                ),
            )
            if cursor.rowcount != 1:
                raise RunStateError("Idempotency claim was not pending for this request.")

    def release_idempotency_request(self, scope: str, key: str, request_sha256: str, claim_token: str) -> None:
        """Release this owner's pending claim after a failed submission."""

        with self.transaction() as connection:
            connection.execute(
                "DELETE FROM api_idempotency WHERE scope = ? AND idempotency_key = ? "
                "AND request_sha256 = ? AND response_status = 0 AND response_json = ?",
                (scope, key, request_sha256, claim_token),
            )

    def list_runs(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._connection.execute(
                """
                SELECT r.id, r.name, r.status, r.created_at, r.started_at, r.finished_at, r.updated_at,
                       r.config_json,
                       COUNT(i.query_id) AS total_items,
                       SUM(CASE WHEN i.status = 'completed' THEN 1 ELSE 0 END) AS completed_items,
                       SUM(CASE WHEN i.status = 'failed' THEN 1 ELSE 0 END) AS failed_items,
                       SUM(CASE WHEN i.status = 'cancelled' THEN 1 ELSE 0 END) AS cancelled_items,
                       COALESCE(AVG(CASE WHEN i.status = 'completed' THEN i.latency_ms END), NULL) AS mean_latency_ms
                FROM runs r
                LEFT JOIN run_items i ON i.run_id = r.id
                GROUP BY r.id
                ORDER BY r.created_at DESC
                """
            ).fetchall()
        result = []
        for row in rows:
            config = RunConfig.model_validate_json(row["config_json"])
            total = int(row["total_items"] or 0)
            completed = int(row["completed_items"] or 0)
            failed = int(row["failed_items"] or 0)
            cancelled = int(row["cancelled_items"] or 0)
            result.append(
                {
                    "id": row["id"],
                    "name": row["name"],
                    "status": row["status"],
                    "created_at": row["created_at"],
                    "started_at": row["started_at"],
                    "finished_at": row["finished_at"],
                    "updated_at": row["updated_at"],
                    "total_items": total,
                    "completed_items": completed,
                    "failed_items": failed,
                    "cancelled_items": cancelled,
                    "progress": round((completed + failed) / total, 4) if total else 0.0,
                    "mean_latency_ms": round(row["mean_latency_ms"], 3) if row["mean_latency_ms"] is not None else None,
                    "dataset_id": config.dataset_id,
                    "dataset_version": config.dataset_version,
                    "dataset_sha256": config.dataset_sha256,
                    "selected_query_count": len(set(config.query_ids)) if config.query_ids else 0,
                    "relevance_threshold": config.relevance_threshold,
                    "k": config.k,
                    "providers": [{"id": p.id, "name": p.name, "provider": p.provider} for p in config.providers],
                    "synthetic": None,
                }
            )
        return result

    @staticmethod
    def _run_summary_from_row(row: sqlite3.Row) -> dict[str, Any]:
        config = RunConfig.model_validate_json(row["config_json"])
        total = int(row["total_items"] or 0)
        completed = int(row["completed_items"] or 0)
        failed = int(row["failed_items"] or 0)
        cancelled = int(row["cancelled_items"] or 0)
        return {
            "id": row["id"],
            "name": row["name"],
            "status": row["status"],
            "created_at": row["created_at"],
            "started_at": row["started_at"],
            "finished_at": row["finished_at"],
            "updated_at": row["updated_at"],
            "total_items": total,
            "completed_items": completed,
            "failed_items": failed,
            "cancelled_items": cancelled,
            "progress": round((completed + failed) / total, 4) if total else 0.0,
            "mean_latency_ms": round(row["mean_latency_ms"], 3) if row["mean_latency_ms"] is not None else None,
            "dataset_id": config.dataset_id,
            "dataset_version": config.dataset_version,
            "dataset_sha256": config.dataset_sha256,
            "selected_query_count": len(set(config.query_ids)) if config.query_ids else 0,
            "relevance_threshold": config.relevance_threshold,
            "k": config.k,
            "providers": [{"id": p.id, "name": p.name, "provider": p.provider} for p in config.providers],
            "synthetic": None,
        }

    def list_runs_page(
        self,
        *,
        limit: int = 100,
        cursor: str | None = None,
        search: str | None = None,
    ) -> dict[str, Any]:
        """Keyset-paginated run summaries with bounded page size and server search.

        Ordering is created_at DESC, id DESC. The opaque cursor encodes the last
        returned pair so inserts/deletes do not shift later pages. Search covers
        id, name, status, dataset/config fields and provider names in config_json.
        """
        import base64

        bounded = max(1, min(int(limit), 200))
        clauses: list[str] = []
        params: list[Any] = []
        needle = (search or "").strip()
        if needle:
            escaped = needle.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            like = f"%{escaped}%"
            clauses.append(
                "(r.id LIKE ? ESCAPE '\\' OR r.name LIKE ? ESCAPE '\\' "
                "OR r.status LIKE ? ESCAPE '\\' OR r.config_json LIKE ? ESCAPE '\\')"
            )
            params.extend([like, like, like, like])
        before: tuple[str, str] | None = None
        if cursor:
            try:
                decoded = json.loads(base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8"))
                before = (str(decoded[0]), str(decoded[1]))
            except Exception as exc:
                raise ConfigError("Invalid run-list cursor.") from exc
            clauses.append("(r.created_at < ? OR (r.created_at = ? AND r.id < ?))")
            params.extend([before[0], before[0], before[1]])
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        with self._lock:
            rows = self._connection.execute(
                f"""
                SELECT r.id, r.name, r.status, r.created_at, r.started_at, r.finished_at, r.updated_at,
                       r.config_json,
                       COUNT(i.query_id) AS total_items,
                       SUM(CASE WHEN i.status = 'completed' THEN 1 ELSE 0 END) AS completed_items,
                       SUM(CASE WHEN i.status = 'failed' THEN 1 ELSE 0 END) AS failed_items,
                       SUM(CASE WHEN i.status = 'cancelled' THEN 1 ELSE 0 END) AS cancelled_items,
                       COALESCE(AVG(CASE WHEN i.status = 'completed' THEN i.latency_ms END), NULL) AS mean_latency_ms
                FROM runs r
                LEFT JOIN run_items i ON i.run_id = r.id
                {where}
                GROUP BY r.id
                ORDER BY r.created_at DESC, r.id DESC
                LIMIT ?
                """,  # noqa: S608 - where fragments are fixed clauses with bound values
                (*params, bounded + 1),
            ).fetchall()
        has_more = len(rows) > bounded
        visible = rows[:bounded]
        next_cursor = None
        if has_more and visible:
            last = visible[-1]
            token = json.dumps([last["created_at"], last["id"]]).encode("utf-8")
            next_cursor = base64.urlsafe_b64encode(token).decode("ascii").rstrip("=")
            # Restore padding for the documented urlsafe base64 cursor.
            next_cursor += "=" * (-len(next_cursor) % 4)
        return {
            "runs": [self._run_summary_from_row(row) for row in visible],
            "next_cursor": next_cursor,
            "limit": bounded,
        }

    def set_run_status(
        self,
        run_id: str,
        status: str,
        *,
        allowed_from: set[str] | None = None,
        event: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> None:
        now = utc_now_iso()
        with self.transaction() as connection:
            current = connection.execute(
                "SELECT status, started_at FROM runs WHERE id = ?", (run_id,)
            ).fetchone()
            if current is None:
                raise NotFoundError(f"Benchmark run not found: {run_id}")
            if allowed_from is not None and current["status"] not in allowed_from:
                raise RunStateError(f"Cannot move run {run_id} from {current['status']} to {status}")
            started = now if status == "running" and current["started_at"] is None else None
            finished = now if status in TERMINAL_STATUSES else None
            cursor = connection.execute(
                """
                UPDATE runs
                SET status = ?, updated_at = ?,
                    started_at = COALESCE(started_at, ?),
                    finished_at = CASE WHEN ? IS NOT NULL THEN ? WHEN ? IN ('pending','running','paused') THEN NULL ELSE finished_at END
                WHERE id = ? AND status = ?
                """,
                (status, now, started, finished, finished, status, run_id, current["status"]),
            )
            if cursor.rowcount != 1:
                raise RunStateError(f"Run {run_id} changed while moving to {status}")
            self._event(connection, run_id, event or f"status:{status}", payload)

    # -- Cross-process run ownership and atomic finalization -----------------
    def acquire_run_lease(
        self, run_id: str, owner_id: str, *, ttl_seconds: float = 60.0
    ) -> bool:
        """Acquire or take over an expired execution lease atomically."""

        now = utcnow()
        expires = now + timedelta(seconds=ttl_seconds)
        with self.immediate_transaction() as connection:
            if connection.execute("SELECT 1 FROM runs WHERE id = ?", (run_id,)).fetchone() is None:
                raise NotFoundError(f"Benchmark run not found: {run_id}")
            row = connection.execute(
                "SELECT owner_id, expires_at FROM run_leases WHERE run_id = ?", (run_id,)
            ).fetchone()
            if (
                row is not None
                and row["owner_id"] != owner_id
                and parse_utc(row["expires_at"]) > now
            ):
                return False
            connection.execute(
                """
                INSERT INTO run_leases(run_id, owner_id, acquired_at, heartbeat_at, expires_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(run_id) DO UPDATE SET
                    owner_id = excluded.owner_id,
                    acquired_at = excluded.acquired_at,
                    heartbeat_at = excluded.heartbeat_at,
                    expires_at = excluded.expires_at
                """,
                (run_id, owner_id, now.isoformat(), now.isoformat(), expires.isoformat()),
            )
            return True

    def renew_run_lease(
        self, run_id: str, owner_id: str, *, ttl_seconds: float = 60.0
    ) -> bool:
        now = utcnow()
        expires = now + timedelta(seconds=ttl_seconds)
        with self.immediate_transaction() as connection:
            row = connection.execute(
                "SELECT owner_id, expires_at FROM run_leases WHERE run_id = ?", (run_id,)
            ).fetchone()
            if (
                row is None
                or row["owner_id"] != owner_id
                or parse_utc(row["expires_at"]) <= now
            ):
                return False
            cursor = connection.execute(
                "UPDATE run_leases SET heartbeat_at = ?, expires_at = ? WHERE run_id = ? AND owner_id = ?",
                (now.isoformat(), expires.isoformat(), run_id, owner_id),
            )
            return cursor.rowcount == 1

    def release_run_lease(self, run_id: str, owner_id: str) -> None:
        with self.immediate_transaction() as connection:
            connection.execute(
                "DELETE FROM run_leases WHERE run_id = ? AND owner_id = ?", (run_id, owner_id)
            )

    def lease_owner(self, run_id: str) -> str | None:
        with self._lock:
            row = self._connection.execute(
                "SELECT owner_id, expires_at FROM run_leases WHERE run_id = ?", (run_id,)
            ).fetchone()
        if row is None or parse_utc(row["expires_at"]) <= utcnow():
            return None
        return str(row["owner_id"])

    def finalize_run(
        self,
        run_id: str,
        *,
        owner_id: str | None = None,
        request_pause: bool = False,
        pause_event: str = "paused",
        worker_errors: list[str] | None = None,
    ) -> str:
        """Atomically settle a run from its persisted status and item counts.

        This closes the race where pause/cancel arrives after the worker loop
        observes no active futures but before the run status is written.
        """

        now = utc_now_iso()
        errors = list(worker_errors or [])
        with self.immediate_transaction() as connection:
            run_row = connection.execute(
                "SELECT status, started_at FROM runs WHERE id = ?", (run_id,)
            ).fetchone()
            if run_row is None:
                raise NotFoundError(f"Benchmark run not found: {run_id}")
            status = str(run_row["status"])
            if status in TERMINAL_STATUSES:
                return status
            if owner_id is not None:
                lease = connection.execute(
                    "SELECT owner_id, expires_at FROM run_leases WHERE run_id = ?", (run_id,)
                ).fetchone()
                if (
                    lease is None
                    or lease["owner_id"] != owner_id
                    or parse_utc(lease["expires_at"]) <= utcnow()
                ):
                    raise RunStateError(
                        f"Run {run_id} lost its execution lease; refusing to finalize stale ownership."
                    )
            count_rows = connection.execute(
                "SELECT status, COUNT(*) AS count FROM run_items WHERE run_id = ? GROUP BY status",
                (run_id,),
            ).fetchall()
            counts = {"pending": 0, "running": 0, "completed": 0, "failed": 0, "cancelled": 0}
            counts.update({row["status"]: int(row["count"]) for row in count_rows})
            counts["total"] = sum(counts.values())
            if status == "paused":
                return "paused"
            if status == "cancelling":
                connection.execute(
                    "UPDATE run_items SET status = 'cancelled', finished_at = COALESCE(finished_at, ?) "
                    "WHERE run_id = ? AND status IN ('pending','running')",
                    (now, run_id),
                )
                connection.execute(
                    "UPDATE runs SET status = 'cancelled', updated_at = ?, finished_at = COALESCE(finished_at, ?) WHERE id = ?",
                    (now, now, run_id),
                )
                self._event(connection, run_id, "cancelled", {"counts": counts})
                return "cancelled"
            if request_pause:
                connection.execute(
                    "UPDATE runs SET status = 'paused', updated_at = ?, started_at = COALESCE(started_at, ?) WHERE id = ?",
                    (now, now, run_id),
                )
                self._event(
                    connection,
                    run_id,
                    pause_event,
                    {"counts": counts, "worker_errors": errors},
                )
                return "paused"
            if counts["pending"] > 0 or counts["running"] > 0:
                connection.execute(
                    "UPDATE runs SET status = 'paused', updated_at = ?, started_at = COALESCE(started_at, ?) WHERE id = ?",
                    (now, now, run_id),
                )
                self._event(connection, run_id, "paused_with_pending", {"counts": counts})
                return "paused"
            if counts["total"] > 0 and counts["failed"] == counts["total"]:
                final_status = "failed"
            elif counts["failed"] > 0:
                final_status = "completed_with_errors"
            else:
                final_status = "completed"
            connection.execute(
                "UPDATE runs SET status = ?, updated_at = ?, started_at = COALESCE(started_at, ?), finished_at = ? WHERE id = ?",
                (final_status, now, now, now, run_id),
            )
            self._event(
                connection,
                run_id,
                "finished",
                {"counts": counts, "worker_errors": errors},
            )
            return final_status

    def update_run_fields(self, run_id: str, **fields: Any) -> None:
        allowed = {"started_at", "finished_at", "notes", "updated_at"}
        unknown = set(fields) - allowed
        if unknown:
            raise ValueError(f"Unsupported run fields: {sorted(unknown)}")
        fields["updated_at"] = utc_now_iso()
        assignments = ", ".join(f"{name} = ?" for name in fields)
        with self.transaction() as connection:
            connection.execute(
                f"UPDATE runs SET {assignments} WHERE id = ?",  # noqa: S608 - fixed column allowlist
                (*fields.values(), run_id),
            )

    def add_event(self, run_id: str, kind: str, payload: dict[str, Any] | None = None) -> None:
        with self.transaction() as connection:
            self._event(connection, run_id, kind, payload)

    def events(self, run_id: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._connection.execute(
                "SELECT seq, at, kind, payload_json FROM run_events WHERE run_id = ? ORDER BY seq",
                (run_id,),
            ).fetchall()
        return [
            {
                "seq": row["seq"],
                "at": row["at"],
                "kind": row["kind"],
                "payload": json.loads(row["payload_json"]) if row["payload_json"] else None,
            }
            for row in rows
        ]

    # ---------- deterministic answer-artifact evaluations ----------

    @staticmethod
    def _answer_evaluation_metadata(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "run_id": row["run_id"],
            "provider_id": row["provider_id"],
            "evaluator_id": row["evaluator_id"],
            "evaluator_version": row["evaluator_version"],
            "answers_sha256": row["answers_sha256"],
            "created_at": row["created_at"],
        }

    def save_answer_evaluation(
        self, *, run_id: str, provider_id: str, result: dict[str, Any]
    ) -> dict[str, Any]:
        """Persist an immutable deterministic answer evaluation under a new id."""

        self.require_run(run_id)
        evaluation_id = new_id("answer")
        created_at = utc_now_iso()
        stored = {**result, "evaluation_id": evaluation_id, "evaluated_at": created_at}
        evaluator = stored.get("evaluator") or {}
        answer_artifact = stored.get("answer_artifact") or {}
        evaluator_id = str(evaluator.get("id") or "")
        evaluator_version = str(evaluator.get("version") or "")
        answers_sha256 = str(answer_artifact.get("answers_sha256") or "")
        with self.transaction() as connection:
            connection.execute(
                "INSERT INTO answer_evaluations(id, run_id, provider_id, evaluator_id, evaluator_version, answers_sha256, created_at, result_json) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    evaluation_id,
                    run_id,
                    provider_id,
                    evaluator_id,
                    evaluator_version,
                    answers_sha256,
                    created_at,
                    json.dumps(stored, ensure_ascii=False),
                ),
            )
        return {
            "id": evaluation_id,
            "run_id": run_id,
            "provider_id": provider_id,
            "evaluator_id": evaluator_id,
            "evaluator_version": evaluator_version,
            "answers_sha256": answers_sha256,
            "created_at": created_at,
            "result": stored,
        }

    def list_answer_evaluations(self, run_id: str | None = None) -> list[dict[str, Any]]:
        """Return newest-first answer-evaluation metadata plus summary for UI lists."""

        if run_id is not None:
            self.require_run(run_id)
            with self._lock:
                rows = self._connection.execute(
                    "SELECT * FROM answer_evaluations WHERE run_id = ? ORDER BY created_at DESC, id DESC",
                    (run_id,),
                ).fetchall()
        else:
            with self._lock:
                rows = self._connection.execute(
                    "SELECT * FROM answer_evaluations ORDER BY created_at DESC, id DESC"
                ).fetchall()
        items: list[dict[str, Any]] = []
        for row in rows:
            result = json.loads(row["result_json"])
            evaluator = result.get("evaluator") or {}
            items.append(
                {
                    **self._answer_evaluation_metadata(row),
                    "evaluation_id": result.get("evaluation_id", row["id"]),
                    "evaluated_at": result.get("evaluated_at", row["created_at"]),
                    "summary": result.get("summary"),
                    "coverage": result.get("coverage"),
                    "provider": result.get("provider"),
                    "answer_artifact": result.get("answer_artifact"),
                    "evaluator": {
                        "id": evaluator.get("id"),
                        "name": evaluator.get("name"),
                        "version": evaluator.get("version"),
                        "kind": evaluator.get("kind"),
                    },
                }
            )
        return items

    def get_answer_evaluation(self, evaluation_id: str) -> dict[str, Any] | None:
        """Return one persisted answer evaluation with its complete result."""

        with self._lock:
            row = self._connection.execute(
                "SELECT * FROM answer_evaluations WHERE id = ?", (evaluation_id,)
            ).fetchone()
        if row is None:
            return None
        return {
            **self._answer_evaluation_metadata(row),
            "result": json.loads(row["result_json"]),
        }

    # ---------- experimental LLM-judge evaluations ----------

    @staticmethod
    def _judge_evaluation_metadata(row: sqlite3.Row | Mapping[str, Any]) -> dict[str, Any]:
        return {
            "id": row["id"],
            "run_id": row["run_id"],
            "provider_id": row["provider_id"],
            "evaluator_id": row["evaluator_id"],
            "evaluator_version": row["evaluator_version"],
            "prompt_version": row["prompt_version"],
            "judge_model": row["judge_model"],
            "answers_sha256": row["answers_sha256"],
            "created_at": row["created_at"],
        }

    def save_judge_evaluation(
        self, *, run_id: str, provider_id: str, result: dict[str, Any]
    ) -> dict[str, Any]:
        """Persist an immutable, explicitly opt-in LLM-judge result under a new id."""

        self.require_run(run_id)
        evaluation_id = new_id("judge")
        created_at = utc_now_iso()
        stored = {**result, "evaluation_id": evaluation_id, "evaluated_at": created_at}
        evaluator = stored.get("evaluator") or {}
        judge = stored.get("judge") or {}
        answer_artifact = stored.get("answer_artifact") or {}
        evaluator_id = str(evaluator.get("id") or "")
        evaluator_version = str(evaluator.get("version") or "")
        prompt_version = str(evaluator.get("prompt_version") or "")
        judge_model = str(judge.get("model") or "")
        answers_sha256 = str(answer_artifact.get("answers_sha256") or "")
        with self.transaction() as connection:
            connection.execute(
                "INSERT INTO judge_evaluations(id, run_id, provider_id, evaluator_id, evaluator_version, "
                "prompt_version, judge_model, answers_sha256, created_at, result_json) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    evaluation_id,
                    run_id,
                    provider_id,
                    evaluator_id,
                    evaluator_version,
                    prompt_version,
                    judge_model,
                    answers_sha256,
                    created_at,
                    json.dumps(stored, ensure_ascii=False),
                ),
            )
        return {
            **self._judge_evaluation_metadata(
                {
                    "id": evaluation_id,
                    "run_id": run_id,
                    "provider_id": provider_id,
                    "evaluator_id": evaluator_id,
                    "evaluator_version": evaluator_version,
                    "prompt_version": prompt_version,
                    "judge_model": judge_model,
                    "answers_sha256": answers_sha256,
                    "created_at": created_at,
                }
            ),
            "evaluation_id": evaluation_id,
            "evaluated_at": created_at,
            "summary": stored.get("summary"),
            "coverage": stored.get("coverage"),
            "provider": stored.get("provider"),
            "answer_artifact": stored.get("answer_artifact"),
            "evaluator": {
                "id": evaluator.get("id"),
                "name": evaluator.get("name"),
                "version": evaluator.get("version"),
                "kind": evaluator.get("kind"),
                "prompt_version": evaluator.get("prompt_version"),
            },
            "result": stored,
        }

    def list_judge_evaluations(self, run_id: str | None = None) -> list[dict[str, Any]]:
        """Return newest-first stored judge-estimate metadata with summary and identity."""

        if run_id is not None:
            self.require_run(run_id)
            with self._lock:
                rows = self._connection.execute(
                    "SELECT * FROM judge_evaluations WHERE run_id = ? ORDER BY created_at DESC, id DESC",
                    (run_id,),
                ).fetchall()
        else:
            with self._lock:
                rows = self._connection.execute(
                    "SELECT * FROM judge_evaluations ORDER BY created_at DESC, id DESC"
                ).fetchall()
        items: list[dict[str, Any]] = []
        for row in rows:
            result = json.loads(row["result_json"])
            evaluator = result.get("evaluator") or {}
            items.append(
                {
                    **self._judge_evaluation_metadata(row),
                    "evaluation_id": result.get("evaluation_id", row["id"]),
                    "evaluated_at": result.get("evaluated_at", row["created_at"]),
                    "summary": result.get("summary"),
                    "coverage": result.get("coverage"),
                    "provider": result.get("provider"),
                    "answer_artifact": result.get("answer_artifact"),
                    "evaluator": {
                        "id": evaluator.get("id"),
                        "name": evaluator.get("name"),
                        "version": evaluator.get("version"),
                        "kind": evaluator.get("kind"),
                        "prompt_version": evaluator.get("prompt_version"),
                    },
                }
            )
        return items

    def get_judge_evaluation(self, evaluation_id: str) -> dict[str, Any] | None:
        """Return one persisted judge evaluation with its complete result."""

        with self._lock:
            row = self._connection.execute(
                "SELECT * FROM judge_evaluations WHERE id = ?", (evaluation_id,)
            ).fetchone()
        if row is None:
            return None
        return {
            **self._judge_evaluation_metadata(row),
            "result": json.loads(row["result_json"]),
        }

    def counts(self, run_id: str) -> dict[str, int]:
        with self._lock:
            rows = self._connection.execute(
                "SELECT status, COUNT(*) AS count FROM run_items WHERE run_id = ? GROUP BY status",
                (run_id,),
            ).fetchall()
        counts = {"pending": 0, "running": 0, "completed": 0, "failed": 0, "cancelled": 0}
        counts.update({row["status"]: int(row["count"]) for row in rows})
        counts["total"] = sum(counts.values())
        return counts

    def requeue_running(self, run_id: str) -> int:
        """Recover items left running by an interrupted process."""

        with self.transaction() as connection:
            cursor = connection.execute(
                "UPDATE run_items SET status = 'pending', started_at = NULL WHERE run_id = ? AND status = 'running'",
                (run_id,),
            )
            return int(cursor.rowcount or 0)

    def claim_items(
        self,
        run_id: str,
        limit: int,
        *,
        provider_capacities: Mapping[str, int] | None = None,
    ) -> list[dict[str, Any]]:
        """Atomically claim pending work for a worker process.

        ``provider_capacities`` optionally caps how many newly claimed items
        each provider may receive (adaptive throttling). A provider already at
        capacity is skipped without blocking other providers' pending work.
        """

        if limit <= 0:
            return []
        now = utc_now_iso()
        with self.transaction() as connection:
            remaining = dict(provider_capacities) if provider_capacities is not None else None
            select_columns = "query_id, provider_id, ordinal, attempts"
            if remaining is None:
                rows = connection.execute(
                    f"""
                    SELECT {select_columns}
                    FROM run_items
                    WHERE run_id = ? AND status = 'pending'
                    ORDER BY ordinal
                    LIMIT ?
                    """,
                    (run_id, limit),
                ).fetchall()
            else:
                available = {
                    provider_id: capacity
                    for provider_id, capacity in remaining.items()
                    if capacity > 0
                }
                if not available:
                    return []
                rows = []
                # Bound each per-provider scan by that provider's available
                # capacity (and the overall claim limit). Without this, at
                # concurrency 1 the old fetch-all scanned every remaining row
                # on every claim, making queue work quadratic.
                for provider_id, capacity in available.items():
                    rows.extend(
                        connection.execute(
                            f"""
                            SELECT {select_columns}
                            FROM run_items
                            WHERE run_id = ? AND status = 'pending' AND provider_id = ?
                            ORDER BY ordinal
                            LIMIT ?
                            """,
                            (run_id, provider_id, min(capacity, limit)),
                        ).fetchall()
                    )
                rows.sort(key=lambda row: (int(row["ordinal"]), str(row["provider_id"])))
            if not rows:
                return []
            claimed: list[dict[str, Any]] = []
            for row in rows:
                if len(claimed) >= limit:
                    break
                provider_id = str(row["provider_id"])
                if remaining is not None and remaining.get(provider_id, 0) <= 0:
                    continue
                cursor = connection.execute(
                    """
                    UPDATE run_items
                    SET status = 'running', attempts = attempts + 1, started_at = ?, finished_at = NULL
                    WHERE run_id = ? AND query_id = ? AND provider_id = ? AND status = 'pending'
                    """,
                    (now, run_id, row["query_id"], row["provider_id"]),
                )
                if cursor.rowcount == 1:
                    item = dict(row)
                    item["attempts"] = int(row["attempts"]) + 1
                    claimed.append(item)
                    if remaining is not None:
                        remaining[provider_id] = remaining.get(provider_id, 0) - 1
        return claimed

    def complete_item(
        self,
        run_id: str,
        query_id: str,
        provider_id: str,
        response: RetrievalResponse,
        evaluation: QueryEvaluation,
        *,
        latency_ms: float,
        store_raw: bool,
        attempt: int | None = None,
    ) -> bool:
        stored = response.model_copy(deep=True)
        if not store_raw:
            stored.raw_response = None
            stored.diagnostics = {
                k: v for k, v in stored.diagnostics.items() if k not in {"raw_headers", "request_headers"}
            }
        now = utc_now_iso()
        with self.transaction() as connection:
            cursor = connection.execute(
                """
                UPDATE run_items
                SET status = 'completed', finished_at = ?, latency_ms = ?,
                    response_json = ?, evaluation_json = ?, error_json = NULL
                WHERE run_id = ? AND query_id = ? AND provider_id = ?
                  AND status = 'running' AND (? IS NULL OR attempts = ?)
                """,
                (
                    now,
                    latency_ms,
                    stored.model_dump_json(),
                    evaluation.model_dump_json(),
                    run_id,
                    query_id,
                    provider_id,
                    attempt,
                    attempt,
                ),
            )
            return cursor.rowcount == 1

    def fail_item(
        self,
        run_id: str,
        query_id: str,
        provider_id: str,
        error: ErrorRecord,
        evaluation: QueryEvaluation,
        *,
        latency_ms: float | None,
        attempt: int | None = None,
    ) -> bool:
        now = utc_now_iso()
        with self.transaction() as connection:
            cursor = connection.execute(
                """
                UPDATE run_items
                SET status = 'failed', finished_at = ?, latency_ms = ?, error_json = ?, evaluation_json = ?
                WHERE run_id = ? AND query_id = ? AND provider_id = ?
                  AND status = 'running' AND (? IS NULL OR attempts = ?)
                """,
                (
                    now,
                    latency_ms,
                    error.model_dump_json(),
                    evaluation.model_dump_json(),
                    run_id,
                    query_id,
                    provider_id,
                    attempt,
                    attempt,
                ),
            )
            return cursor.rowcount == 1

    def release_item(
        self,
        run_id: str,
        query_id: str,
        provider_id: str,
        *,
        attempt: int | None = None,
    ) -> bool:
        """Return an in-flight retry to the pending queue without failing it."""

        with self.transaction() as connection:
            cursor = connection.execute(
                """
                UPDATE run_items
                SET status = 'pending', started_at = NULL, finished_at = NULL, latency_ms = NULL,
                    response_json = NULL, evaluation_json = NULL, error_json = NULL
                WHERE run_id = ? AND query_id = ? AND provider_id = ?
                  AND status = 'running' AND (? IS NULL OR attempts = ?)
                """,
                (run_id, query_id, provider_id, attempt, attempt),
            )
            return cursor.rowcount == 1

    def items(self, run_id: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._connection.execute(
                "SELECT * FROM run_items WHERE run_id = ? ORDER BY ordinal",
                (run_id,),
            ).fetchall()
        result: list[dict[str, Any]] = []
        for row in rows:
            result.append(
                {
                    "run_id": row["run_id"],
                    "query_id": row["query_id"],
                    "provider_id": row["provider_id"],
                    "ordinal": row["ordinal"],
                    "status": row["status"],
                    "attempts": row["attempts"],
                    "started_at": row["started_at"],
                    "finished_at": row["finished_at"],
                    "latency_ms": row["latency_ms"],
                    "response": (
                        RetrievalResponse.model_validate_json(row["response_json"])
                        if row["response_json"]
                        else None
                    ),
                    "evaluation": (
                        QueryEvaluation.model_validate_json(row["evaluation_json"])
                        if row["evaluation_json"]
                        else None
                    ),
                    "error": ErrorRecord.model_validate_json(row["error_json"]) if row["error_json"] else None,
                }
            )
        return result

    def item_index(self, run_id: str) -> list[dict[str, Any]]:
        """Lightweight ID/status projection for resume and retry routing."""
        with self._lock:
            rows = self._connection.execute(
                "SELECT query_id, provider_id, ordinal, status FROM run_items "
                "WHERE run_id = ? ORDER BY ordinal",
                (run_id,),
            ).fetchall()
        return [
            {
                "query_id": row["query_id"],
                "provider_id": row["provider_id"],
                "ordinal": row["ordinal"],
                "status": row["status"],
            }
            for row in rows
        ]

    def summary_items(self, run_id: str) -> list[dict[str, Any]]:
        """Full evaluation records for summaries, with raw provider payloads stripped in SQLite.

        Overview/history aggregation needs latency, usage, costs and normalized
        hit summaries but never the potentially megabyte raw provider response.
        JSON1 removes that field before Python parses the row, so large raw
        payloads are not decoded into Python objects for these summaries.
        """
        with self._lock:
            rows = self._connection.execute(
                """
                SELECT run_id, query_id, provider_id, ordinal, status, attempts,
                       started_at, finished_at, latency_ms,
                       CASE WHEN response_json IS NULL THEN NULL
                            ELSE json_remove(response_json, '$.raw_response') END AS response_json,
                       evaluation_json, error_json
                FROM run_items WHERE run_id = ? ORDER BY ordinal
                """,
                (run_id,),
            ).fetchall()
        result: list[dict[str, Any]] = []
        for row in rows:
            result.append(
                {
                    "run_id": row["run_id"],
                    "query_id": row["query_id"],
                    "provider_id": row["provider_id"],
                    "ordinal": row["ordinal"],
                    "status": row["status"],
                    "attempts": row["attempts"],
                    "started_at": row["started_at"],
                    "finished_at": row["finished_at"],
                    "latency_ms": row["latency_ms"],
                    "response": (
                        RetrievalResponse.model_validate_json(row["response_json"])
                        if row["response_json"]
                        else None
                    ),
                    "evaluation": (
                        QueryEvaluation.model_validate_json(row["evaluation_json"])
                        if row["evaluation_json"]
                        else None
                    ),
                    "error": ErrorRecord.model_validate_json(row["error_json"]) if row["error_json"] else None,
                }
            )
        return result

    def finalize_ownerless_cancellation(self, run_id: str) -> str:
        """Atomically settle cancellation when no live lease owner can observe it.

        If a live owner exists this raises RunStateError and callers must only
        set "cancelling" and let that owner finalize. Repeating the call after
        terminal cancellation is an idempotent no-op. Item cancellation, status
        and the single terminal event share one IMMEDIATE transaction, so an
        interruption cannot leave pending/running items with no owner.
        """
        now = utc_now_iso()
        with self.immediate_transaction() as connection:
            run_row = connection.execute(
                "SELECT status FROM runs WHERE id = ?", (run_id,)
            ).fetchone()
            if run_row is None:
                raise NotFoundError(f"Benchmark run not found: {run_id}")
            status = str(run_row["status"])
            if status in TERMINAL_STATUSES:
                return status
            lease = connection.execute(
                "SELECT owner_id, expires_at FROM run_leases WHERE run_id = ?", (run_id,)
            ).fetchone()
            if lease is not None and parse_utc(lease["expires_at"]) > utcnow():
                raise RunStateError(
                    f"Run {run_id} has a live execution owner; only that owner may finalize cancellation."
                )
            connection.execute(
                "UPDATE run_items SET status = 'cancelled' WHERE run_id = ? AND status IN ('pending','running')",
                (run_id,),
            )
            rows = connection.execute(
                "SELECT status, COUNT(*) AS count FROM run_items WHERE run_id = ? GROUP BY status",
                (run_id,),
            ).fetchall()
            counts = {"pending": 0, "running": 0, "completed": 0, "failed": 0, "cancelled": 0}
            counts.update({row["status"]: int(row["count"]) for row in rows})
            counts["total"] = sum(counts.values())
            connection.execute(
                "UPDATE runs SET status = 'cancelled', updated_at = ?, "
                "finished_at = COALESCE(finished_at, ?) WHERE id = ?",
                (now, now, run_id),
            )
            self._event(connection, run_id, "cancelled", {"counts": counts, "ownerless_recovery": True})
        return "cancelled"

    def cancel_unfinished_items(self, run_id: str) -> None:
        with self.transaction() as connection:
            connection.execute(
                "UPDATE run_items SET status = 'cancelled' WHERE run_id = ? AND status IN ('pending','running')",
                (run_id,),
            )

    def delete_run(self, run_id: str) -> None:
        record = self.require_run(run_id)
        if record.status in {"running", "cancelling", "paused", "pending"}:
            raise RunStateError(f"Cannot delete active run {run_id}; cancel it first")
        with self.transaction() as connection:
            connection.execute("DELETE FROM runs WHERE id = ?", (run_id,))

    def summary_counts(self) -> dict[str, int]:
        with self._lock:
            rows = self._connection.execute("SELECT status, COUNT(*) AS count FROM runs GROUP BY status").fetchall()
        return {row["status"]: int(row["count"]) for row in rows}

    # Named helpers for API/runner clarity.
    def pending_count(self, run_id: str) -> int:
        return self.counts(run_id)["pending"]

    def progress(self, run_id: str) -> dict[str, Any]:
        counts = self.counts(run_id)
        with self._lock:
            active_rows = self._connection.execute(
                "SELECT query_id, provider_id FROM run_items WHERE run_id = ? AND status = 'running' ORDER BY ordinal LIMIT 8",
                (run_id,),
            ).fetchall()
        active_items = [{"query_id": row["query_id"], "provider_id": row["provider_id"]} for row in active_rows]
        total = max(counts["total"], 1)
        run = self.require_run(run_id)
        completed = counts["completed"] + counts["failed"]
        started = run.started_at
        elapsed_seconds = None
        if started:
            end = run.finished_at or (
                run.updated_at if run.status in {"paused", "cancelling"} else utcnow()
            )
            elapsed_seconds = max(0.0, (end - started).total_seconds())
        eta_seconds = None
        if (
            run.status == "running"
            and completed >= 5
            and counts["pending"] + counts["running"] > 0
            and elapsed_seconds is not None
        ):
            eta_seconds = round(
                max(0.0, elapsed_seconds / completed * (counts["pending"] + counts["running"])), 2
            )
        return {
            "run_id": run_id,
            "status": run.status,
            "counts": counts,
            "completed_fraction": round(completed / total, 4),
            "elapsed_seconds": round(elapsed_seconds, 3) if elapsed_seconds is not None else None,
            "eta_seconds": eta_seconds,
            "eta_is_estimate": eta_seconds is not None,
            "active_items": active_items,
        }
