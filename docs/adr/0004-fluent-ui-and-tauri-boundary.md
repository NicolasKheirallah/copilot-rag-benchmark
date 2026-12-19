# ADR 0004: Fluent UI React v9 browser application; Tauri shell boundary

- Status: Accepted (browser app); scaffold boundary for desktop
- Date: 2026-12-18
- Context: v0.1 foundation

## Context

The product needs an accessible, information-dense, Windows/Microsoft-365-aligned UI that can also run on macOS/Linux. A desktop wrapper was requested, but bundling Python, signing installers, and validating Tauri packaging is a distinct release-engineering effort from the evaluation foundation.

## Decision

- Build the application with Vite, React 18, Fluent UI React v9 components, Fluent 2 design tokens, Recharts for bar/trend visualizations, TanStack React Query for server state, and Zustand for persisted appearance preferences.
- The verified delivery path is the SPA built to `apps/app/dist` and served by the local Python engine. It remains loopback-only. The app has no Microsoft logo and is marked not affiliated/endorsed by Microsoft.
- Use Fluent light, dark, and high-contrast themes; density and reduced-motion preferences; semantic landmarks and headings; command palette; keyboard-focus styles; accessible data-table alternatives for charts. HTML report previews use a sandboxed iframe; reports are script-free.
- Keep report rendering in Python so CLI and UI share the canonical escaping/comparability/labels. UI never invents metrics.
- Include a minimal Tauri 2 Rust shell scaffold that opens a configured local engine URL in a native webview. It is a boundary/prototype only: not a bundled Python sidecar, not a signed installer, and not part of the verified default gates. Its build status is recorded in the quality scorecard.
- Future desktop work must provide a sidecar/runtime lifecycle, per-process token handoff, clean shutdown, signing/notarization, updater policy, and clean-VM installation evidence before being called a desktop product.

## Consequences

- The browser application is testable with Vitest/Testing Library, Playwright, and axe-core smoke checks today. Browser matrix coverage is Chromium only in the checked-in suite.
- The design leans on Fluent design tokens and neutral surfaces rather than generic dashboard styling. Product naming requires trademark review before distribution.
- Production JS currently ships as one large chunk; code splitting is planned polish, not a correctness issue.
- Users seeking a packaged desktop app must currently use the CLI + browser path; the Tauri scaffold is explicitly unverified as distribution.

## Evidence

`apps/app`, `src/copilot_rag_benchmark/api.py`, `src/copilot_rag_benchmark/reporting.py`, `apps/app/e2e/app.spec.ts`, `docs/FEATURES.md`, `docs/QUALITY_SCORECARD.md`.
