import { Button, Tab, TabList } from "@fluentui/react-components";
import {
  ArrowRightRegular,
  OpenRegular,
  PlugConnectedRegular,
  ShieldRegular,
} from "@fluentui/react-icons";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, formatApiError } from "../api/client";
import type { ProviderDefinition } from "../api/types";
import {
  EmptyBlock,
  ErrorBlock,
  InlineNotice,
  LoadingBlock,
  PageHeader,
  SectionHeader,
  ToneBadge,
} from "../components/ui";
import {
  executionModeLabel,
  maturityLabel,
  providerCapabilitySummary,
} from "../lib/format";

type ProviderFilter = "all" | "custom-rag" | "microsoft-365";

function CapabilityChip({ on, children }: { on: boolean; children: string }) {
  return (
    <li className={`capability-chip ${on ? "is-on" : ""}`}>
      {on ? "✓ " : "— "}
      {children}
    </li>
  );
}

function ProviderCard({ provider, onUse }: { provider: ProviderDefinition; onUse: () => void }) {
  const caps = provider.capabilities;
  return (
    <article className="provider-card" aria-labelledby={`provider-${provider.key}`}>
      <div className="provider-card-head">
        <div style={{ minWidth: 0 }}>
          <h3 className="provider-title" id={`provider-${provider.key}`}>
            {provider.name}
          </h3>
          <code className="provider-key">{provider.key}</code>
        </div>
        <div className="row" style={{ justifyContent: "flex-end" }}>
          <ToneBadge tone={provider.runnable_now ? "success" : "neutral"}>
            {provider.runnable_now ? "Runnable now" : "Setup required"}
          </ToneBadge>
          {!provider.live_verified ? <ToneBadge tone="warning">Live tenant unverified</ToneBadge> : null}
          {provider.execution_modes.includes("fixture") ? (
            <ToneBadge tone="brand">Fixture mode available</ToneBadge>
          ) : null}
        </div>
      </div>
      <p className="provider-description">{provider.short_description}</p>
      <div className="row" style={{ marginBottom: 10 }}>
        {provider.execution_modes.map((mode) => (
          <ToneBadge key={mode} tone={mode === "local" ? "success" : mode === "fixture" ? "warning" : "brand"}>
            {executionModeLabel(mode)}
          </ToneBadge>
        ))}
        <ToneBadge tone={caps.maturity === "ga" ? "success" : caps.maturity === "preview" ? "warning" : "neutral"}>
          {maturityLabel(caps.maturity)}
        </ToneBadge>
      </div>
      <ul className="capability-list" aria-label="Declared capabilities">
        <CapabilityChip on={caps.metadata_filters}>Metadata filters</CapabilityChip>
        <CapabilityChip on={caps.passage_retrieval}>Passage-capable</CapabilityChip>
        <CapabilityChip on={caps.pagination}>Pagination</CapabilityChip>
        <CapabilityChip on={caps.relevance_scores}>Native score</CapabilityChip>
        <CapabilityChip on={caps.permission_trimming === "provider"}>Service ACL trimming</CapabilityChip>
        <CapabilityChip on={caps.permission_trimming === "local"}>Local ACL trimming</CapabilityChip>
      </ul>
      <p className="small muted" style={{ marginBottom: 12 }}>
        {providerCapabilitySummary(provider)}
      </p>
      <dl className="provider-facts">
        <div className="provider-fact">
          <dt>Authentication</dt>
          <dd>{provider.requires}</dd>
        </div>
        <div className="provider-fact">
          <dt>Cost</dt>
          <dd>{provider.cost_summary}</dd>
        </div>
        <div className="provider-fact">
          <dt>Score meaning</dt>
          <dd>{caps.score_semantics}</dd>
        </div>
        <div className="provider-fact">
          <dt>Result unit</dt>
          <dd>
            {caps.result_unit === "document" ? "Document-level" : "Grounding passage / chunk"} ·{" "}
            {caps.ranking_policy === "provider_order"
              ? "provider order preserved"
              : caps.ranking_policy === "score_desc_derived"
                ? "derived score-descending order (provider returns unordered results)"
                : "unranked"}
          </dd>
        </div>
        {provider.credential_env ? (
          <div className="provider-fact">
            <dt>Credential</dt>
            <dd>
              <code>{provider.credential_env}</code> ·{" "}
              {provider.credential_present
                ? "detected in server environment (value never shown)"
                : "not detected in server environment; OS keychain may still hold a token"}
            </dd>
          </div>
        ) : null}
      </dl>
      <details style={{ marginBottom: 10 }}>
        <summary className="small">Limits and adapter notes</summary>
        <ul className="provider-limits" style={{ marginTop: 6 }}>
          {provider.limits.map((limit) => (
            <li key={limit}>{limit}</li>
          ))}
          {caps.notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      </details>
      <div className="provider-footer">
        <a href={provider.docs_url} target="_blank" rel="noreferrer" className="small">
          Official docs <OpenRegular aria-hidden style={{ verticalAlign: "middle" }} />
        </a>
        <Button
          appearance="secondary"
          size="small"
          icon={<ArrowRightRegular />}
          iconPosition="after"
          onClick={onUse}
        >
          Use in benchmark
        </Button>
      </div>
    </article>
  );
}

export function ProvidersPage() {
  const navigate = useNavigate();
  const [filter, setFilter] = useState<ProviderFilter>("all");
  const providersQuery = useQuery({
    queryKey: ["providers"],
    queryFn: ({ signal }) => api.providers(signal),
  });
  const header = (
    <PageHeader
      eyebrow="Retrieval adapters"
      title="Provider Manager"
      subtitle="Inspect what each retrieval provider actually does, what it needs, and which evidence is verified."
      actions={
        <Button
          appearance="primary"
          icon={<PlugConnectedRegular />}
          onClick={() => navigate("/benchmarks")}
        >
          Build a benchmark
        </Button>
      }
    />
  );
  if (providersQuery.isLoading) {
    return (
      <>
        {header}
        <LoadingBlock label="Loading provider declarations…" />
      </>
    );
  }
  if (!providersQuery.data) {
    return (
      <>
        {header}
        <ErrorBlock message={formatApiError(providersQuery.error)} onRetry={() => void providersQuery.refetch()} />
      </>
    );
  }
  const providers = providersQuery.data.providers;
  const local = providers.filter((provider) => provider.family === "custom-rag");
  const microsoft = providers.filter((provider) => provider.family === "microsoft-365");
  const runnableNow = providers.filter((provider) => provider.runnable_now).length;
  const visible = providers.filter((provider) => filter === "all" || provider.family === filter);
  return (
    <>
      {header}
      <div className="stack">
        {providersQuery.isError ? (
          <InlineNotice intent="warning" title="Provider declarations refresh interrupted">
            Showing the last loaded provider declarations; a background refresh failed.{" "}
            <Button size="small" appearance="subtle" onClick={() => void providersQuery.refetch()}>
              Retry
            </Button>
          </InlineNotice>
        ) : null}
        <InlineNotice intent="warning" title="Documented capability is not the same as live verification">
          Microsoft Retrieval, Graph Search, and Work IQ adapters implement the documented request shape and are
          covered by raw-response fixture tests. No credentials were available in this workspace, so live tenant
          behavior, effective permissions, rate limits, and billing remain unverified. Fixture results are never
          evidence of live vendor performance.
        </InlineNotice>
        <div className="panel panel-muted">
          <div className="row" style={{ justifyContent: "space-between" }}>
            <div className="row" style={{ gap: 16 }}>
              <span className="row" style={{ gap: 6 }}>
                <ShieldRegular aria-hidden />
                <strong>{runnableNow}</strong> provider{runnableNow === 1 ? "" : "s"} runnable now
              </span>
              <span className="muted small">
                {microsoft.length} Microsoft adapters · live verification requires a tenant owner
              </span>
            </div>
            <TabList
              size="small"
              selectedValue={filter}
              onTabSelect={(_, data) => setFilter(data.value as ProviderFilter)}
              aria-label="Filter providers by family"
            >
              <Tab value="all">All ({providers.length})</Tab>
              <Tab value="custom-rag">Local ({local.length})</Tab>
              <Tab value="microsoft-365">Microsoft 365 ({microsoft.length})</Tab>
            </TabList>
          </div>
        </div>

        {filter !== "microsoft-365" && local.length > 0 ? (
          <section aria-labelledby="local-providers-heading">
            <SectionHeader
              title="Local reference providers"
              note="Build a deterministic index from the frozen benchmark corpus in-process"
            />
            <span className="sr-only" id="local-providers-heading">
              Local reference providers
            </span>
            <div className="provider-grid">
              {local.map((provider) => (
                <ProviderCard
                  key={provider.key}
                  provider={provider}
                  onUse={() => navigate(`/benchmarks?providers=${encodeURIComponent(provider.key)}`)}
                />
              ))}
            </div>
          </section>
        ) : null}

        {filter !== "custom-rag" && microsoft.length > 0 ? (
          <section aria-labelledby="microsoft-providers-heading">
            <SectionHeader
              title="Microsoft 365 retrieval adapters"
              note="Delegated authentication only; adapter must preserve source metadata, ordering policy, and limits"
            />
            <span className="sr-only" id="microsoft-providers-heading">
              Microsoft 365 retrieval adapters
            </span>
            <div className="provider-grid">
              {microsoft.map((provider) => (
                <ProviderCard
                  key={provider.key}
                  provider={provider}
                  onUse={() => navigate(`/benchmarks?providers=${encodeURIComponent(provider.key)}`)}
                />
              ))}
            </div>
          </section>
        ) : null}

        {visible.length === 0 ? (
          <div className="panel">
            <EmptyBlock icon={<PlugConnectedRegular />} title="No provider matches this filter">
              Choose another family filter.
            </EmptyBlock>
          </div>
        ) : null}
      </div>
    </>
  );
}
