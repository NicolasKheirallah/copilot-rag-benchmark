# Dependency advisory audit — 2026-12-19

Command: `node scripts/audit-dependencies.mjs`

Result: **dependency advisory audit passed** (exit 0).

- `uv export --frozen --all-groups --all-extras` frozen Python lock; pinned `pip-audit==2.10.1` against OSV: **No known vulnerabilities found**.
- `pnpm --dir apps/app audit --prod`: **No known vulnerabilities found**.
- `pnpm --dir apps/app audit` including dev tooling: **No known vulnerabilities found**.

These are point-in-time local advisory lookups against frozen dependency graphs. They do not prove the absence of vulnerabilities, cover transitive native/bundled artifacts, or verify that the GitHub-hosted CI dependency-audit job has executed. The separate CI-execution limitation remains under RAG-CLI-008/RAG-SEC-015.
