# Fluent Design and Accessibility Plan

- **Status:** Phase 0 product design direction — not implemented UI and not an accessibility conformance claim
- **Research date:** 2026-12-18 (Europe/Stockholm)
- **Scope:** product design principles, planned shell/screens, Fluent 2 and Fluent UI React v9 usage, token/theme decisions, accessible data displays, keyboard and reduced-motion requirements.

**Evidence rule:** Microsoft/Fluent and W3C statements are cited. Product layouts, component choices and interaction rules not found in those sources are **our design decisions**. No screen, test, audit or conformance result is claimed. The Fluent 2 home and accessibility pages returned HTTP 200 but their bodies were too truncated to support specific claims; they are listed with that limitation and are not used as detailed requirements evidence.

## 1. Design principles (our decisions)

1. **Evidence before ranking.** Every provider result carries its evidence level, source, score kind and limits. The interface should make "documented", "fixture only", "live not verified" and "unknown" impossible to miss.
2. **Comparable, not falsely unified.** Show Microsoft and custom-RAG results side by side under one judged query set, but never hide that scores, units, filters and limits differ. No single composite "winner" score.
3. **Uncertainty is first-class.** Confidence intervals, coverage, errors, unjudged returns, missing sources and missing scores are part of the main results, not footnotes.
4. **Local-first and quiet by default.** Datasets, judgments, runs and reports stay local. Network calls are explicit, user-initiated live mode, with a cost/permission preflight. No cloud account is required for local/fixture work.
5. **Progressive disclosure.** Summary first, then per-query evidence, raw provider data and provenance. A reviewer can go from a chart to the exact hit and source without losing context.
6. **Accessible by design, not by retrofit.** Keyboard operation, screen-reader structure, contrast, reflow and reduced motion are acceptance requirements. The target is **WCAG 2.2 AA**, with selected best-practice/AAA criteria (e.g. reduced motion) treated as design goals; conformance must be tested before it is claimed.
7. **Fluent where it helps, not as a veneer.** Use Fluent UI React v9 components, tokens and provider semantics as the design-system base (Fluent 2 design principles encourage adapting to the platform and reusing familiar patterns), while keeping the benchmark-specific evidence, tables and charts clear [F3].

## 2. Planned application shell

A desktop window with a persistent left navigation and a workspace header. This is a low-fidelity information architecture, not a claim that these screens exist.

```
┌─────────────────────────────────────────────────────────────────────┐
│ Workspace [dataset ▾]                         Local / fixture  ⚙  │
├──────────────┬──────────────────────────────────────────────────────┤
│ Home         │  Page title + concise state summary                 │
│ Datasets     │  Preflight / freshness / permission / cost notices  │
│ Providers    │  Primary content                                   │
│ Run          │  Accessible table ⇄ optional chart                  │
│ Results      │  Detail drawer / inspector when a row is selected  │
│ Reports      │                                                      │
│ Settings     │                                                      │
└──────────────┴──────────────────────────────────────────────────────┘
```

- The workspace header always shows **dataset identity/version** and **execution mode** (`local`, `fixture`, `live`); a live run also shows the verification state. This prevents comparing results from different datasets or modes by accident.
- The current page title is the main `<h1>`; page regions use headings and landmarks. Navigation order matches visual order. A skip link reaches main content.
- At narrow widths/zoom, navigation collapses to a drawer and content becomes a single column. Data tables may need two-dimensional scrolling and are exempted from the general reflow requirement; all controls must still reflow and be reachable. Verify at 320 CSS px width / 400% zoom on a 1280 CSS px viewport, per WCAG 2.2 Reflow (1.4.10) [A1].

## 3. Screens and key states (proposed)

| Screen | Purpose | Main content | Required states / accessibility notes |
|---|---|---|---|
| **Home / Start** | Orient and resume safe work | Recent runs, dataset health, provider readiness summary, "Start a run" and "Open sample workspace" actions; explanation of fixture vs live. | Empty state with concrete next steps; never fabricate recent data. Use headings, one primary action. "Live not verified" badge visible when relevant. |
| **Datasets** | Import, inspect and validate judged data | Dataset list; selected dataset manifest, query/judgment counts, source/licence/provenance, validation issues, unjudged counts; import wizard. | Field errors linked to inputs and summarized; file-import progress in status region; license unknown clearly labelled; destructive replace confirms. |
| **Providers** | Explain what each retrieval surface can do | Cards/table for Copilot Retrieval, Graph Search, Work IQ `retrieve`, local custom RAG and fixture mode: capability declaration, auth mode, maturity/preview, cost basis, live verification. | Capabilities that are unknown or unsupported are written as such; no disabled control without explanation. Auth/setup errors explain the user action; secrets never displayed. |
| **Run setup** | Choose a defensible comparison | Dataset snapshot, query selection, unit, K, metrics, providers, filter scope, bootstrap settings, concurrency/timeout, raw-capture toggle. Preflight checklist. | Preflight blocks unsupported K/filter/source combinations. Before live calls: permission/cost notice. Cost shown as documented rate or "Unknown"; Cost = unknown is not zero. |
| **Run monitor** | Observe progress without anxiety | Overall state, per-provider progress, counts complete/failed/empty/throttled, elapsed time, pause/cancel controls, error log. | Progress and "searching/done" use programmatic status messages without stealing focus (WCAG 4.1.3) [A3]. Failures are not disguised as empty results. No rapid flashing or unnecessary motion. |
| **Results overview** | Compare under constraints | Common K, per-provider macro metrics with intervals and denominator, coverage/error counts, duplicate/missing-source/unjudged rates, comparability warnings. Primary scalable table; optional chart with table alternative. | No "winner" banner from a single score. Sortable columns announce state and preserve header semantics. Rows remain distinguishable without colour. Show `n/a` / "not reported" rather than zero. |
| **Query inspector** | Audit individual cases | Query text, judgments, per-provider ranked hits with derived/provider order, score kind/value or "not reported", source status, extract/passages, citation links, errors. | Master–detail layout has ordered headings; selection can be made by keyboard; detail heading receives focus only on explicit navigation; Back/Escape returns focus to originating row. Long extracts wrap; source links have clear names. |
| **Reports / Export** | Produce a reproducible artifact | Run manifest, dataset hash, provider configs, code/docs versions, metric definitions, results, CIs, coverage, limitations, raw-capture notice. Accessible summary plus JSON/CSV exports (planned). | Export result/status announced; include date/time and execution mode. Do not omit failure/unjudged warnings from the human-readable summary. |
| **Settings / About** | User control and provenance | Appearance (system/light/dark), data/storage location, raw-capture policy, evidence/source versions, licence notices, app version. | Accessible labels; no setting that silently changes all runs. Theme switch must not depend on colour alone. |

## 4. Visual system: FluentProvider, themes and tokens

**Documented base**

- Fluent UI theme is a set of tokens; `FluentProvider` at the root applies tokens as CSS variables. A theme switch changes variables, not component styles. Use imported `tokens` in `makeStyles`; do not use internal CSS variables directly [F5].
- Fluent UI React v9's package guidance is to put a `FluentProvider` with a theme near the root and instantiate components inside its subtree [F4].
- Fluent UI exports `webLightTheme`, `webDarkTheme`, `teamsLightTheme`, `teamsDarkTheme`, and `teamsHighContrastTheme` [F5].
- Fluent docs say Windows High Contrast mode is supported automatically by components and call hard-coded high-contrast themes legacy, to be used only by apps that explicitly support them [F5].
- Fluent docs warn that custom focus indicators can cause serious accessibility consequences and should be created only with designer/accessibility feedback; Fluent components use an outline by default and tabster-based focus handling [F6].

**Our decisions**

- Use `FluentProvider` once at the application root with **`webLightTheme` / `webDarkTheme`**, following the OS colour scheme by default with a manual System/Light/Dark choice. Test both themes; never encode meaning only in a theme's colour.
- Prefer Fluent semantic tokens for foreground, background, strokes, spacing, typography, radii and elevation; no ad-hoc hex colours in components. If chart series need extra colours, define a small documented palette as local design tokens and verify contrast in both themes.
- Follow Windows High Contrast automatically; do not ship a custom high-contrast theme unless specifically validated. Avoid relying on shadows/background fills as the only boundary for controls.
- Set the app root's language, title and focus order. Use logical CSS properties so reading direction/layout can adapt later.
- Theme and density settings are read at the app shell; persisted preference must be local. Theme switching does not reset run state or silently trigger network calls.
- Use Fluent font/type tokens; test 200% text resize (WCAG 1.4.4) and text-spacing overrides; do not clip content in fixed-height rows.

## 5. Fluent UI React v9 components (planned use)

Use the pinned installed version's documented API; confirm availability and maturity before coding. Candidate mapping:

| Need | Fluent UI React v9 building blocks (candidate) | Design note |
|---|---|---|
| Navigation/shell | `FluentProvider`, `Button`, `Menu`/`MenuTrigger`, `Breadcrumb` (if hierarchy warrants), `Tooltip` | Icons only with accessible names; tooltips supplement, not replace, labels. |
| Forms/settings | `Field`, `Input`, `Textarea`, `Dropdown`/`Combobox`, `Checkbox`, `Switch`, `SpinButton` if present in pinned version | Use `Field` label/validation association; errors are text plus programmatic association, not red outline alone. |
| Selection/scope | `Checkbox` groups, `TabList`/`Tab`, `RadioGroup` | Native semantics and visible selection state; do not build custom widgets without keyboard/ARIA review. |
| Tables/results | Semantic `<table>` styled with tokens (preferred baseline); evaluate `DataGrid` only if its installed version meets keyboard/virtualisation needs | A screen-reader-friendly semantic table is the source of truth; charts are alternatives, not replacements. |
| Status/feedback | `MessageBar`, `Toast`/toast API if available, `Spinner`, `ProgressBar`, `Badge`, `Dialog` | Do not use Toast for critical errors that need reading; persistent errors use an in-page MessageBar/alert region. Status must be programmatic and not steal focus. |
| Details | `Dialog`, `Drawer`/overlay if available, `Accordion`, `Tooltip` | Manage initial focus, focus trap and focus return; Escape closes; title/description are linked. |
| Empty/loading state | `Spinner`, skeleton only if it does not delay content, plain text, `Button` | Prefer explanatory empty text over decorative illustrations. Decorative illustrations are marked hidden from assistive technology. |

- Do not remove Fluent focus outlines or `:focus-visible` styling. If a custom focus indicator is ever approved, use Fluent's documented focus helpers and test against WCAG 2.4.7/2.4.13 [F6][A4].
- CSS overrides must not erase built-in ARIA, keyboard handling or disabled-state semantics. Prefer slots/tokens over selector hacks.
- Do not claim using Fluent components makes the app WCAG-conformant. Components provide defaults; the composed screens and content still require testing.

## 6. Accessibility requirements (target: WCAG 2.2 AA)

WCAG 2.2 is a W3C Recommendation dated 12 December 2024 [A1]. The following are our interpretation and design rules; see the Understanding documents for normative wording.

| WCAG 2.2 criterion | Product requirement |
|---|---|
| 1.1.1 Non-text Content (A) | Icons that convey meaning have text alternatives; charts have a concise text summary plus an accessible data table; purely decorative art is hidden. |
| 1.3.1 Info and Relationships (A) | Headings, landmarks, table captions/headers, labelled fields and grouped controls reflect visual structure. Do not use layout tables for page structure. |
| 1.4.1 Use of Color (A) | Status, score quality flags, run state and chart series use text/shape/position as well as colour. "Green = good, red = bad" alone is insufficient. |
| 1.4.3 Contrast (Minimum) (AA) | Text: at least 4.5:1 for normal text and 3:1 for large text. Verify tokens in light/dark themes and disabled states do not hide required information. |
| 1.4.10 Reflow (AA) | At 320 CSS px width (400% zoom at 1280 px) content reflows without loss; data tables may scroll in two dimensions. Controls never require horizontal page scrolling. |
| 1.4.11 Non-text Contrast (AA) | Control boundaries, focus indicators, chart lines/markers and meaningful icons meet 3:1 against adjacent colours in each state. |
| 2.1.1 Keyboard (A) | All functionality is operable through a keyboard interface. Do not rely on drag-only actions; WCAG 2.2 dragging alternatives (2.5.7) apply if dragging is introduced. |
| 2.1.2 No Keyboard Trap (A) | Dialogs/menus can be exited with Escape or standard controls; focus returns to a sensible trigger. |
| 2.1.4 Character Key Shortcuts (A) | If single-character shortcuts are added, allow remapping/removal or only activate on focus; do not create invisible global single-key actions. |
| 2.3.3 Animation from Interactions (AAA, adopted as best practice) | Non-essential interaction-triggered motion can be disabled; respect `prefers-reduced-motion`; avoid motion needed to understand content [A2]. |
| 2.4.3 Focus Order (A) | Focus order follows meaningful reading order; opening a dialog moves focus inside, closing restores it. Avoid programmatic focus jumps on background updates. |
| 2.4.7 Focus Visible (AA) | Every keyboard-focusable control has a visible focus indicator; never suppress Fluent's indicator without a tested replacement. |
| 2.4.11 Focus Not Obscured (Minimum) (AA) | Sticky headers, toasts and side panels must not completely cover the focused control. |
| 2.4.13 Focus Appearance (AAA, adopted as design goal) | Favor a clearly visible, at least 2 CSS px outline equivalent or better; do not rely on a subtle colour change [A4]. |
| 2.5.8 Target Size (Minimum) (AA) | Interactive targets are at least 24 × 24 CSS px, or satisfy a documented exception; dense table actions need adequate spacing. |
| 3.3.1 Error Identification (A), 3.3.2 Labels or Instructions (A), 3.3.3 Error Suggestion (AA) | Validate with clear text near the control and in an error summary; identify the field and say how to fix it. Never rely only on colour or an icon. |
| 4.1.3 Status Messages (AA) | "Searching…", "Run complete", "Export saved", validation counts and progress use status semantics so assistive technology can announce them without moving focus [A3]. Avoid announcing every progress tick. |

### Keyboard interaction contract

- Tab/Shift+Tab traverses shell controls, page actions, then main content in DOM order. A skip link reaches main content. Menus, tabs, combos and dialogs follow their component's documented keyboard pattern.
- Selecting a result row is possible with Tab/Enter/Space or an explicit "Inspect" button; arrow-key navigation is a convenience, not the only way. The detail region is reachable in reading order.
- Dialog: focus moves to the title or first meaningful control on open, is contained while open, Escape closes (unless destructive confirmation requires explicit choice), and focus returns to the invoking button.
- Sortable table headers are buttons with `aria-sort`; sorting does not move focus unpredictably. Selection persists by stable query/provider ID, not row position.
- No keyboard shortcuts are required to complete a task. Any shortcuts are discoverable and follow 2.1.4. Do not bind bare letter keys globally.

### Reduced motion and live updates

- Watch `prefers-reduced-motion`; when set, remove non-essential transitions, chart entry animation, animated spinners where a static progress indicator suffices, and parallax/scroll effects. Essential feedback may remain but should be minimal. WCAG 2.3.3 explains that interaction-triggered non-essential motion can be disabled and points to `prefers-reduced-motion` as a technique [A2].
- Prefer opacity/instant state changes over sliding panels. Do not automatically scroll or reorder a table under keyboard focus when results update.
- Progress can use a text status plus determinate bar; throttle announcements (e.g. milestone updates) to avoid screen-reader chatter. Status messages must be programmatically determinable without focus (WCAG 4.1.3) [A3].

## 7. Accessible charts and data displays

Charts are a secondary representation of the same data, never the only access path.

- **Default and alternative:** every chart has a concise text takeaway and a data-table equivalent (toggle or adjacent disclosure). The table includes units, denominators, provider labels and interval bounds. The chart has an accessible name/description; if rendered as an image, provide equivalent alt text plus the data table.
- **Encoding:** do not use colour alone. Use direct labels or legends with names, distinct markers/line patterns/dash styles, and position. Keep a limited series count; small multiples are preferable to a crowded multi-line chart. No dual-axis charts for this product.
- **Uncertainty:** show confidence intervals (e.g. error bars with a text/table equivalent); do not imply precision beyond the data. Empty/`n/a`/not-reported states are distinct from zero.
- **Keyboard and focus:** every interactive point/legend can be reached or the table alone is the interactive path. Hover-only tooltips are not the only way to read values; tooltips dismissible, hoverable, persistent per WCAG 1.4.13 and useful with keyboard focus.
- **Motion:** no auto-animating charts; transitions only as optional enhancement and off under reduced motion. Charts update on explicit run selection, not continuously.
- **Screen reader table semantics:** use `<caption>`, column headers with `scope="col"`, row headers with `scope="row"` (e.g. provider), and an accessible name. Avoid canvas-only charts with no text alternative. Values are read in a sensible order.
- **Scale and precision:** label axes and units; round display without hiding underlying precise values (available in the table/export); do not truncate axis baselines to exaggerate differences. Make note of log scales if used (not planned by default).
- **Copy/export:** provide a "Copy data" or export action with a success message; users who cannot use a pointer can retrieve the underlying values.

## 8. Content and status vocabulary (our decisions)

Use consistent, explicit labels:

| State | Display language | Do not say |
|---|---|---|
| Microsoft capability | "Documented · live tenant not verified" | "Verified", "Works with your tenant" |
| Fixture result | "Fixture run — no tenant data or live calls" | "Live" or "Microsoft 365 result" without qualifier |
| Live smoke evidence | "Live smoke observed [date]; not a security/performance audit" | "Production-ready" |
| Unknown result score | "Score not reported" and `score_kind=missing` | "0" or "low relevance" |
| Coverage below 100% | "Completed X of Y planned queries; Z failed" | Hiding failed queries in an average-only view |
| Cost unknown | "Cost unknown — verify pricing" | "$0", "Free", or an estimate without basis |
| Empty valid retrieval | "No results returned" | "Error" or "Failed" |
| Policy/auth denial | "Blocked — requires review" with the documented next step | "No results" or an automatic retry message |
| Unjudged hit | "Not judged — excluded per policy (count)" | "Irrelevant" without qualification |

Preflight warning copy must name the consequence and action, for example: "Work IQ `retrieve` is a preview tool and Copilot Credit rates are not documented in the reviewed sources. Live calls require tenant consent and a billing plan. Continue only after your administrator confirms cost and scope." This is proposed copy, not an audit result.

## 9. Implementation and verification plan (not yet performed)

- Build a small static token sheet for light/dark and check contrast ratios for text, controls, chart series and focus indicators. Record pairs and ratios.
- Component-level accessibility tests for form fields, menus, dialogs, tabs and result tables; run automated checks and manual keyboard-only walkthroughs.
- Screen-reader smoke test (at least one major screen reader on each supported OS family) covering import, preflight, run start/cancel, sorting, opening/inspecting a result, exporting, and error recovery.
- Text scaling/zoom at 200% and reflow at 320 CSS px; high-contrast/forced-colors mode; reduced-motion mode; long dataset/provider names.
- Verify that all charts have equivalent tables and text summaries; verify status announcements are not excessive.
- Publish an accessibility statement only after testing; do not claim WCAG conformance now. Note Fluent docs warn custom focus indicators need expert review [F6].

## 10. Explicit non-claims

- No application screen, component, chart or theme has been implemented or tested as part of this research.
- No WCAG conformance, VPAT/ACR, or assistive-technology compatibility claim is made.
- The Fluent 2 home and accessibility page fetches were truncated; specific claims above rely on the fetched design-principles page, Fluent UI React v9 package/theming/focus docs, and WCAG/WAI sources as cited. If the Fluent 2 site changes, re-check the linked pages.
- "Fluent 2" design language and "Fluent UI React v9" are related but distinct; this plan uses React v9 components/tokens, not a claim of full Fluent 2 certification.

## Sources

All URLs accessed **2026-12-18 (Europe/Stockholm)** via `web_fetch`; fetched means HTTP 200. Last-updated dates shown where present.

| Tag | Title | URL | Last updated | Verification status |
|---|---|---|---|---|
| F1 | Fluent 2 Design System — home | <https://fluent2.microsoft.design/> | Not shown | Fetched HTTP 200; content heavily truncated — used only as design-system landing reference. |
| F2 | Fluent 2 Design System — Accessibility | <https://fluent2.microsoft.design/accessibility> | Not shown | Fetched HTTP 200; content truncated — not used for specific requirements. |
| F3 | Fluent 2 Design System — Design principles | <https://fluent2.microsoft.design/design-principles> | Not shown | Fetched HTTP 200; "Natural on every platform" section and platform-adaptive principle reviewed (page truncated). |
| F4 | `@fluentui/react-components` — npm README | <https://www.npmjs.com/package/@fluentui/react-components> | Not shown; version 9.75.3 on access | Fetched; FluentProvider/theme guidance, package MIT licence reviewed. |
| F5 | Fluent UI React — Theming (source doc) | <https://raw.githubusercontent.com/microsoft/fluentui/master/apps/public-docsite-v9/src/Concepts/Theming.mdx> | Not shown; accessed 2026-12-18 | Fetched; token/CSS-variable mechanism, themes, high-contrast and custom focus guidance reviewed. |
| F6 | Fluent UI React — Focus indicator (source doc) | <https://raw.githubusercontent.com/microsoft/fluentui/master/apps/public-docsite-v9/src/Concepts/Accessibility/FocusIndicator.mdx> | Not shown; accessed 2026-12-18 | Fetched; tabster, default outline and custom-indicator warning reviewed. |
| F7 | Fluent UI React — Accessibility experiences (source doc) | <https://raw.githubusercontent.com/microsoft/fluentui/master/apps/public-docsite-v9/src/Concepts/Accessibility/AccessibleExperiences.mdx> | Not shown; accessed 2026-12-18 | Fetched; headings, labels, contrast, focus, status and high-contrast checklist reviewed. |
| A1 | Web Content Accessibility Guidelines (WCAG) 2.2 | <https://www.w3.org/TR/WCAG22/> | 2024-12-12 | Fetched; W3C Recommendation, conformance levels and success-criteria list reviewed. |
| A2 | Understanding SC 2.3.3: Animation from Interactions | <https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html> | Updated 2025-09-16 | Fetched; AAA criterion, `prefers-reduced-motion` examples reviewed. |
| A3 | Understanding SC 4.1.3: Status Messages | <https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html> | Updated 2026-10-04 | Fetched; AA criterion, search/status examples and focus distinction reviewed. |
| A4 | Understanding SC 2.4.13: Focus Appearance | <https://www.w3.org/WAI/WCAG22/Understanding/focus-appearance.html> | Updated 2026-11-16 | Fetched; AAA criterion, 2 CSS px perimeter and 3:1 change-of-contrast explanation reviewed. |

Internal references: [FEASIBILITY_REPORT.md](FEASIBILITY_REPORT.md), [API_CAPABILITIES.md](API_CAPABILITIES.md), [EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md).
