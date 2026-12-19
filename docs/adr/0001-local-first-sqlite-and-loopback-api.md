# ADR 0001: Local-first workspace, SQLite checkpoints, loopback API

- Status: Accepted
- Date: 2026-12-18
- Context: v0.1 foundation

## Context

Benchmark evidence includes queries, corpus text, qrels, per-query provider responses, latency, cost observations, and reports. A trustworthy workbench must keep run evidence reproducible and inspectable without making a cloud account a prerequisite. The same evidence feeds a CLI and a browser UI.

## Decision

- One workspace directory owns `config.toml`, `benchmark.sqlite3`, and datasets. No cloud backend is used.
- SQLite WAL is the durable authority for runs, query/provider items, checkpointed evidence, and events. JSON fields preserve versioned Pydantic records.
- The runner and CLI share one orchestration path. A loopback-only Python HTTP server exposes the same engine to the browser UI and serves the built SPA.
- The API requires a random per-process bearer token; the browser launch URL carries it once, stores it in `sessionStorage`, and removes it from the address bar. Host/Origin checks limit cross-origin and DNS-rebinding access.
- Raw provider payloads are retained locally only when a run opts in. Reports omit raw responses; workspace file access is the remaining protection boundary.

## Consequences

- A run is useful offline and survives process restarts. Item claims are atomic; resuming requeues `running` items, so provider calls can execute at least once after a crash.
- There is no multi-user tenancy, remote sync, server-side access control, or encryption at rest. Local OS permissions are the boundary.
- SQLite is sufficient for a single local workspace and modest concurrency. Higher-throughput/distributed execution is future work.
- The API surface is intentionally small and loopback-only; it is not a public backend.

## Evidence

`src/copilot_rag_benchmark/store.py`, `runner.py`, `api.py`, and tests `test_runner.py`, `test_api.py`, `test_security.py`.
