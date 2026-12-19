import { Button, Field, Input } from "@fluentui/react-components";
import { useState, type FormEvent } from "react";
import { setSessionToken } from "../api/client";
import { InlineNotice, Kbd } from "./ui";

export function SessionGate({
  onAttach,
  notice,
}: {
  onAttach: (token: string) => void;
  notice?: string | null;
}) {
  const [value, setValue] = useState("");
  const [error, setError] = useState<string | null>(null);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const token = value.trim();
    if (!token) {
      setError("Enter the session token from the local engine launch URL.");
      return;
    }
    setError(null);
    onAttach(token);
  }

  return (
    <main className="session-gate" id="main-content">
      <section className="session-card" aria-labelledby="session-title">
        <div className="brand-mark" aria-hidden>
          CR
        </div>
        <div className="page-eyebrow">Local engine · authenticated session</div>
        <h1 id="session-title">Connect this tab to your local workspace</h1>
        <p>
          Copilot RAG Benchmark serves this interface from a loopback-only local engine. The engine prints
          an authenticated launch URL when you run <code>copilot-rag-benchmark serve --ui-dir apps/app/dist</code>.
          Open that URL directly. If the session token was removed from the address bar, paste it below.
        </p>
        <div className="inline-notice">
          <strong>The local engine and default retrieval path stay on this machine.</strong> External LLM
          generation or judging runs only when workspace privacy configuration and per-request consent both
          allow it. This session token authenticates the tab to the local engine and is kept only for this tab.
        </div>
        {notice ? (
          <div className="session-notice" role="alert">
            <InlineNotice intent="warning" title="Local session needs to be reattached">
              {notice}
            </InlineNotice>
          </div>
        ) : null}
        <form className="session-form" onSubmit={handleSubmit}>
          <Field
            label="Local session token"
            validationMessage={error ?? undefined}
            validationState={error ? "error" : "none"}
            hint="The value after ?token= in the launch URL. It is not a Microsoft access token."
          >
            <Input
              type="password"
              value={value}
              onChange={(_, data) => setValue(data.value)}
              autoComplete="off"
              spellCheck={false}
              aria-label="Local session token"
              placeholder="Paste local session token"
            />
          </Field>
          <div className="row">
            <Button type="submit" appearance="primary">
              Attach local session
            </Button>
          </div>
        </form>
        <p className="small muted" style={{ marginTop: 16, marginBottom: 0 }}>
          Tip: press <Kbd>Ctrl</Kbd> <Kbd>K</Kbd> inside the app to open the command palette. The local engine
          never stores this token in benchmark configs or reports.
        </p>
      </section>
    </main>
  );
}
