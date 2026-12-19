# Bounded SQLite contention probe — 2026-12-19

Command: `uv run python scripts/sqlite_contention_probe.py --output docs/audit/SQLITE_CONTENTION_2026-12-19.json`. Machine-readable evidence: [SQLITE_CONTENTION_2026-12-19.json](SQLITE_CONTENTION_2026-12-19.json). Probe id `sqlite-contention-bounded-v1`; schema/journal and timings are from this local macOS run only.

## Observed result

- 6 writer connections × 8 sequences = **48 create→running→completed run sequences**, all observed completed in the final integrity-checked workspace (expected 48).
- 4 concurrent reader connections took **66 list/summary snapshots** during writers. Zero exceptions, zero alive threads after joins.
- Writer sequence latency: median 0.484 ms, p95 12.344 ms, max 24.727 ms (n=48). Reader snapshot: median 0.487 ms, p95 1.534 ms, max 1.936 ms (n=66). These are timings for this probe, not provider latency or an SLA.
- Large-result storage: 1,024 KiB event payload written in 5.056 ms, read in 0.794 ms, exact text round-trip true.
- Many-provider contention: one run with 16 provider configs × 27 query items = **432/432 items read**; create 1.451 ms, items read 0.621 ms.
- `integrity_ok: true`, `journal_mode: wal`, schema accepted, elapsed 0.062 s.

## Scope / limitations

This is a very short bounded local thread probe using separate SQLite connections in one temp workspace. It does not establish long-duration soak stability, cross-host/network-filesystem safety, multi-process fairness, arbitrary payload limits, or an SLA. It supplies measured contention evidence for RAG-STORE-010 only; sustained qualification and broader load remain open, so the capability stays Partial.
