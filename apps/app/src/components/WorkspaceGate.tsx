import { Button, Checkbox } from "@fluentui/react-components";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { api, formatApiError } from "../api/client";
import { ErrorBlock, InlineNotice, LoadingBlock } from "./ui";

export function WorkspaceGate({ children }: { children: ReactNode }) {
  const [seedDemo, setSeedDemo] = useState(true);
  const statusQuery = useQuery({
    queryKey: ["workspace-status"],
    queryFn: ({ signal }) => api.workspaceStatus(signal),
    retry: false,
  });
  const initialize = useMutation({
    mutationFn: (withDemo: boolean) => api.initializeWorkspace({ seed_demo: withDemo }),
    onSuccess: async () => {
      await statusQuery.refetch();
    },
  });

  if (statusQuery.isLoading) {
    return (
      <main className="session-gate" id="main-content">
        <LoadingBlock label="Checking local workspace…" />
      </main>
    );
  }
  if (statusQuery.isError) {
    return (
      <main className="session-gate" id="main-content">
        <ErrorBlock
          title="Could not check this workspace"
          message={formatApiError(statusQuery.error)}
          onRetry={() => void statusQuery.refetch()}
        />
      </main>
    );
  }
  if (!statusQuery.data || statusQuery.data.initialized) {
    return <>{children}</>;
  }

  const busy = initialize.isPending;
  return (
    <main className="session-gate" id="main-content">
      <section className="session-card" aria-labelledby="workspace-setup-title">
        <div className="brand-mark" aria-hidden>
          CR
        </div>
        <div className="page-eyebrow">Local engine · first-run setup</div>
        <h1 id="workspace-setup-title">Set up this local workspace</h1>
        <p>
          The local engine is running for <code>{statusQuery.data.workspace}</code>, but this folder does not
          have a benchmark database yet. Create it here; no terminal command is needed.
        </p>
        <div className="inline-notice">
          <strong>Local files only.</strong> No dataset is downloaded by the app. An optional synthetic demo
          is generated deterministically on this machine and is never presented as enterprise evidence.
        </div>
        <Checkbox
          checked={seedDemo}
          disabled={busy}
          onChange={(_, data) => setSeedDemo(Boolean(data.checked))}
          label="Seed the deterministic synthetic enterprise dataset (recommended)"
        />
        {initialize.isError ? (
          <InlineNotice intent="error" title="Workspace setup failed">
            {formatApiError(initialize.error)}
          </InlineNotice>
        ) : null}
        <div className="row">
          <Button
            type="button"
            appearance="primary"
            disabled={busy}
            onClick={() => initialize.mutate(seedDemo)}
          >
            {busy
              ? "Initializing workspace…"
              : seedDemo
                ? "Create workspace with demo data"
                : "Create empty workspace"}
          </Button>
        </div>
        <p className="small muted" style={{ marginTop: 16, marginBottom: 0 }}>
          This creates the local SQLite database, config and dataset directories. You can change or remove the
          demo dataset later in the workspace.
        </p>
      </section>
    </main>
  );
}
