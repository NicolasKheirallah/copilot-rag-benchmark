import { spawn, spawnSync } from "node:child_process";
import { readFileSync, rmSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(here, "../../..");
const port = Number(process.env.COPILOT_E2E_PORT ?? "8811");
const token = process.env.COPILOT_E2E_TOKEN ?? "playwright-local-session-token";
const workspace = path.join(repoRoot, ".e2e", "playwright-ui");

function redactDiagnostic(text: string): string {
  // Server startup failures can include the printed launch URL. Never echo
  // any token (including a user-supplied COPILOT_E2E_TOKEN) into test logs.
  let redacted = text;
  if (token.length >= 4) redacted = redacted.split(token).join("[REDACTED_TOKEN]");
  return redacted
    .replace(/([?&]token=)[^\s&"']+/g, "$1[REDACTED_TOKEN]")
    .replace(/\bBearer\s+[A-Za-z0-9._~+/=-]{8,}/g, "Bearer [REDACTED]");
}

async function waitForHealth(url: string, child: ReturnType<typeof spawn>, output: () => string): Promise<void> {
  const deadline = Date.now() + 40_000;
  let lastError: unknown = null;
  while (Date.now() < deadline) {
    if (child.exitCode !== null) {
      throw new Error(`E2E local server exited early (${child.exitCode}).\n${redactDiagnostic(output())}`);
    }
    try {
      const response = await fetch(url, { headers: { Authorization: `Bearer ${token}` } });
      if (response.ok) {
        const payload = (await response.json()) as { service?: string };
        if (payload.service === "copilot-rag-benchmark") return;
      }
      lastError = new Error(`health returned HTTP ${response.status}`);
    } catch (error) {
      lastError = error;
    }
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  throw new Error(`E2E local server never became healthy: ${redactDiagnostic(String(lastError))}\n${redactDiagnostic(output())}`);
}

export default async function globalSetup(): Promise<() => Promise<void>> {
  rmSync(workspace, { recursive: true, force: true });
  const initialized = spawnSync(
    "uv",
    ["run", "copilot-rag-benchmark", "-w", workspace, "init", "--demo", "--json"],
    { cwd: repoRoot, env: process.env, encoding: "utf8" },
  );
  if (initialized.status !== 0) {
    throw new Error(
      `Could not initialize the E2E workspace.\n${redactDiagnostic(initialized.stdout ?? "")}\n${redactDiagnostic(initialized.stderr ?? "")}`,
    );
  }
  // The browser suite exercises the explicit outbound paths with fake
  // loopback endpoints. Opt the disposable E2E workspace in; production
  // defaults remain disabled.
  const configPath = path.join(workspace, "config.toml");
  const configText = readFileSync(configPath, "utf8");
  writeFileSync(
    configPath,
    configText.replace(
      "allow_external_content_upload = false",
      "allow_external_content_upload = true",
    ),
  );

  let output = "";
  const child = spawn(
    "uv",
    [
      "run",
      "copilot-rag-benchmark",
      "-w",
      workspace,
      "serve",
      "--port",
      String(port),
      "--ui-dir",
      "apps/app/dist",
      "--token",
      token,
      "--no-open",
    ],
    { cwd: repoRoot, env: { ...process.env, COPILOT_RAG_BENCHMARK_HOME: workspace }, stdio: ["ignore", "pipe", "pipe"] },
  );
  child.stdout?.on("data", (chunk: Buffer) => {
    output += chunk.toString();
  });
  child.stderr?.on("data", (chunk: Buffer) => {
    output += chunk.toString();
  });

  try {
    await waitForHealth(`http://127.0.0.1:${port}/api/health`, child, () => output);
  } catch (error) {
    child.kill("SIGKILL");
    throw error;
  }
  // Diagnostics are scrubbed by redactDiagnostic before any error is thrown.
  return async () => {
    if (child.exitCode !== null) return;
    child.kill("SIGTERM");
    await Promise.race([
      new Promise<void>((resolve) => child.once("exit", () => resolve())),
      new Promise<void>((resolve) => setTimeout(resolve, 5000)),
    ]);
    if (child.exitCode === null) child.kill("SIGKILL");
  };
}
