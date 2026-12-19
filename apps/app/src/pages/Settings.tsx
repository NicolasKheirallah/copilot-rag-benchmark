import { Button, Radio, RadioGroup, Switch } from "@fluentui/react-components";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import type { Density, ThemePreference } from "../api/types";
import {
  InlineNotice,
  Kbd,
  PageHeader,
  SectionHeader,
  ToneBadge,
} from "../components/ui";
import { formatDateTime, formatNumber } from "../lib/format";
import { useUiStore } from "../stores/ui";

export function SettingsPage() {
  const theme = useUiStore((state) => state.theme);
  const density = useUiStore((state) => state.density);
  const reduceMotion = useUiStore((state) => state.reduceMotion);
  const setTheme = useUiStore((state) => state.setTheme);
  const setDensity = useUiStore((state) => state.setDensity);
  const setReduceMotion = useUiStore((state) => state.setReduceMotion);
  const overviewQuery = useQuery({
    queryKey: ["overview"],
    queryFn: ({ signal }) => api.overview(signal),
  });
  const overview = overviewQuery.data;
  const isMac = typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform);

  return (
    <>
      <PageHeader
        eyebrow="Preferences"
        title="Settings"
        subtitle="Appearance and motion preferences are stored in this browser profile. Workspace privacy and run defaults come from the local config.toml."
      />
      <div className="settings-layout">
        <div className="stack">
          <section className="panel settings-appearance" aria-labelledby="appearance-heading">
            <SectionHeader title="Appearance" note="Changes apply immediately and persist for this browser profile" />
            <span className="sr-only" id="appearance-heading">
              Appearance
            </span>
            <div className="settings-row">
              <div>
                <div className="settings-row-title">Theme</div>
                <p className="settings-row-desc">
                  Fluent light, Fluent dark, or high-contrast palette. System follows your operating system setting and
                  updates when it changes.
                </p>
              </div>
              <div className="settings-control">
                <RadioGroup
                  name="theme"
                  layout="horizontal"
                  value={theme}
                  onChange={(_, data) => setTheme(data.value as ThemePreference)}
                  aria-label="Theme preference"
                >
                  <Radio value="system" label="System" />
                  <Radio value="light" label="Light" />
                  <Radio value="dark" label="Dark" />
                  <Radio value="high-contrast" label="High contrast" />
                </RadioGroup>
              </div>
            </div>
            <div className="settings-row">
              <div>
                <div className="settings-row-title">Density</div>
                <p className="settings-row-desc">
                  Comfortable gives rows more breathing room. Compact tightens table rows and panel padding while
                  keeping the same content and keyboard targets.
                </p>
              </div>
              <div className="settings-control">
                <RadioGroup
                  name="density"
                  layout="horizontal"
                  value={density}
                  onChange={(_, data) => setDensity(data.value as Density)}
                  aria-label="Table density"
                >
                  <Radio value="comfortable" label="Comfortable" />
                  <Radio value="compact" label="Compact" />
                </RadioGroup>
              </div>
            </div>
            <div className="settings-row">
              <div>
                <div className="settings-row-title">Reduce motion</div>
                <p className="settings-row-desc">
                  Disables non-essential transitions and smooth scrolling. Your operating system&apos;s reduced-motion
                  preference is always respected independently of this setting.
                </p>
              </div>
              <div className="settings-control">
                <Switch
                  checked={reduceMotion}
                  onChange={(_, data) => setReduceMotion(data.checked)}
                  label={reduceMotion ? "On" : "Off"}
                  aria-label="Reduce motion"
                />
              </div>
            </div>
          </section>

          <section className="panel" aria-labelledby="shortcuts-heading">
            <SectionHeader title="Keyboard shortcuts" note="Built for keyboard-first inspection and triage" />
            <span className="sr-only" id="shortcuts-heading">
              Keyboard shortcuts
            </span>
            <ul className="shortcut-list">
              <li className="shortcut-row">
                <span>Open the command palette to navigate or toggle appearance</span>
                <span className="shortcut-keys">
                  <Kbd>{isMac ? "⌘" : "Ctrl"}</Kbd>
                  <Kbd>K</Kbd>
                </span>
              </li>
              <li className="shortcut-row">
                <span>Collapse or expand the sidebar</span>
                <span className="shortcut-keys">
                  <Kbd>{isMac ? "⌘" : "Ctrl"}</Kbd>
                  <Kbd>B</Kbd>
                </span>
              </li>
              <li className="shortcut-row">
                <span>Move through command palette results</span>
                <span className="shortcut-keys">
                  <Kbd>↑</Kbd>
                  <Kbd>↓</Kbd>
                </span>
              </li>
              <li className="shortcut-row">
                <span>Run the highlighted command, or close overlays</span>
                <span className="shortcut-keys">
                  <Kbd>Enter</Kbd>
                  <span>/</span>
                  <Kbd>Esc</Kbd>
                </span>
              </li>
              <li className="shortcut-row">
                <span>Skip directly to the main content</span>
                <span className="shortcut-keys">
                  <Kbd>Tab</Kbd>
                  <span>then</span>
                  <Kbd>Enter</Kbd>
                </span>
              </li>
            </ul>
            <p className="small muted" style={{ marginTop: 10, marginBottom: 0 }}>
              Fluent UI tabs, switches, dialogs, drawer focus trapping, and native select controls are keyboard
              operable. Chart data tables provide a non-visual alternative to the plotted marks.
            </p>
          </section>
        </div>

        <div className="stack">
          <section className="panel" aria-labelledby="workspace-settings-heading">
            <SectionHeader title="Local workspace" note="No cloud account or backend is required" />
            <span className="sr-only" id="workspace-settings-heading">
              Local workspace
            </span>
            {overviewQuery.isError && overview ? (
              <InlineNotice intent="warning" title="Workspace configuration refresh interrupted">
                Showing the last loaded workspace configuration; a background refresh failed.{" "}
                <Button size="small" appearance="subtle" onClick={() => void overviewQuery.refetch()}>
                  Retry
                </Button>
              </InlineNotice>
            ) : null}
            {overviewQuery.isLoading ? (
              <p className="small muted">Reading workspace configuration…</p>
            ) : !overview ? (
              <InlineNotice intent="warning" title="Workspace configuration could not be read">
                The local engine is unavailable. Appearance settings still work from this browser profile.{" "}
                <Button size="small" appearance="subtle" onClick={() => void overviewQuery.refetch()}>
                  Retry
                </Button>
              </InlineNotice>
            ) : (
              <>
                <dl className="settings-about">
                  <div>
                    <dt>Workspace</dt>
                    <dd>
                      <code>{overview.app.workspace}</code>
                    </dd>
                  </div>
                  <div>
                    <dt>Config name</dt>
                    <dd>{overview.workspace_config_name}</dd>
                  </div>
                  <div>
                    <dt>App version</dt>
                    <dd>
                      {overview.app.version} · {overview.app.phase}
                    </dd>
                  </div>
                  <div>
                    <dt>Local data</dt>
                    <dd>
                      {formatNumber(overview.datasets.count)} datasets · {formatNumber(overview.datasets.queries)} queries ·{" "}
                      {formatNumber(overview.runs.total)} runs
                    </dd>
                  </div>
                  <div>
                    <dt>Overview refreshed</dt>
                    <dd>{formatDateTime(overview.generated_at)}</dd>
                  </div>
                </dl>
                <div className="row" style={{ marginTop: 14 }}>
                  <ToneBadge tone="success">Loopback API + bearer session</ToneBadge>
                  <ToneBadge tone="success">No default telemetry</ToneBadge>
                  <ToneBadge tone="success">Local SQLite checkpoints</ToneBadge>
                </div>
              </>
            )}
          </section>

          <section className="panel" aria-labelledby="privacy-settings-heading">
            <SectionHeader title="Privacy and retention" note="Defaults come from the workspace config.toml" />
            <span className="sr-only" id="privacy-settings-heading">
              Privacy and retention
            </span>
            {overview ? (
              <>
                <dl className="settings-about">
                  <div>
                    <dt>Raw responses</dt>
                    <dd>
                      {overview.privacy.store_raw_responses
                        ? "Retained locally in SQLite after each query when the run is created with raw storage enabled."
                        : "Not retained by default; query inspector raw payload panels will be empty."}
                    </dd>
                  </div>
                  <div>
                    <dt>External uploads</dt>
                    <dd>
                      {overview.privacy.allow_external_content_upload
                        ? "Permitted for non-loopback HTTPS model endpoints by workspace config. Evaluation Lab still requires explicit consent for each generation or judge call; retrieval and loopback models stay local."
                        : "Disabled for non-loopback model endpoints by workspace config. Loopback models stay local without this flag; remote generation and judging calls are refused."}
                    </dd>
                  </div>
                  <div>
                    <dt>Doctor network calls</dt>
                    <dd>
                      {overview.privacy.allow_network_in_doctor
                        ? "Allowed in workspace config; doctor may test network reachability."
                        : "Disabled. doctor checks local dependencies and credential presence without printing or validating credential values."}
                    </dd>
                  </div>
                  <div>
                    <dt>Report exports</dt>
                    <dd>
                      Raw provider responses are omitted. Only the frozen run snapshot, metric definitions, comparability
                      checks, public provider settings, and per-query metrics are included.
                    </dd>
                  </div>
                </dl>
                <p className="small muted" style={{ marginTop: 12, marginBottom: 0 }}>
                  To change these defaults, edit <code>config.toml</code> in the local workspace. Credentials are never
                  stored there; delegated tokens come from environment variables or the optional OS keychain.
                </p>
              </>
            ) : (
              <p className="small muted">Privacy defaults appear when the local engine is reachable.</p>
            )}
          </section>

          <section className="panel" aria-labelledby="about-heading">
            <SectionHeader title="About this build" note="v0.1 foundation · early alpha" />
            <span className="sr-only" id="about-heading">
              About this build
            </span>
            <p className="small" style={{ color: "var(--colorNeutralForeground2)" }}>
              Copilot RAG Benchmark is an open-source, local-first evaluation workbench for Microsoft 365 Copilot
              Retrieval, Microsoft Graph Search, Work IQ retrieval, and custom RAG. It is not affiliated with or endorsed
              by Microsoft. Product naming remains subject to trademark review.
            </p>
            <p className="small" style={{ color: "var(--colorNeutralForeground2)", marginBottom: 0 }}>
              This foundation implements reproducible retrieval metrics, local BM25/vector/hybrid baselines,
              fixture-tested Microsoft adapters, checkpointed execution, paired bootstrap comparisons, safe report
              exports, and a Fluent 2 interface. The Evaluation Lab evaluates imported answer artifacts with
              deterministic citation and lexical checks, and separately offers consent-gated external LLM answer
              generation and uncalibrated LLM-judge estimates for non-loopback endpoints when workspace privacy
              permits. Those model estimates are not ground truth and are never merged into retrieval metrics.
            </p>
          </section>
        </div>
      </div>
    </>
  );
}
