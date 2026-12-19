import fs from "node:fs";
import path from "node:path";
import { assert, finish, repoRoot } from "./lib/verify.mjs";

const requiredFiles = [
  "README.md",
  "LICENSE",
  "CONTRIBUTING.md",
  "CODE_OF_CONDUCT.md",
  "SECURITY.md",
  "CHANGELOG.md",
  "EVALUATION_METHODOLOGY.md",
  "API_CAPABILITIES.md",
  "GATES.md",
  "docs/ARCHITECTURE.md",
  "docs/FEATURES.md",
  "docs/ROADMAP.md",
  "docs/DEVELOPMENT.md",
  "docs/QUALITY_SCORECARD.md",
  "docs/LIVE_VALIDATION.md",
  "docs/REGRESSION_GATING.md",
  "docs/PROVIDER_PLUGINS.md",
  "docs/screenshots/README.md",
  "scripts/README.md",
  "examples/README.md",
  "examples/local-benchmark.toml",
  "examples/answer-artifacts.example.json",
  "examples/provider_plugins/echo_provider.py",
  "apps/desktop/README.md",
  ".github/workflows/ci.yml",
  ".github/PULL_REQUEST_TEMPLATE.md",
  ".github/ISSUE_TEMPLATE/bug_report.yml",
  ".github/ISSUE_TEMPLATE/feature_request.yml",
  "apps/app/playwright.config.ts",
  "apps/app/e2e/app.spec.ts",
  "apps/app/e2e/global-setup.ts",
  "apps/desktop/src-tauri/Cargo.toml",
  "apps/desktop/src-tauri/tauri.conf.json",
];

function read(relative) {
  return fs.readFileSync(path.join(repoRoot, relative), "utf8");
}

try {
  for (const file of requiredFiles) {
    assert(fs.existsSync(path.join(repoRoot, file)), `missing required project file ${file}`);
    assert(read(file).trim().length > 0, `required project file is empty: ${file}`);
  }
  const liveValidation = read("docs/LIVE_VALIDATION.md");
  for (const phrase of ["HTTP 403", "User does not have valid license", "not broad live validation", "Work IQ"]) {
    assert(liveValidation.includes(phrase), `live validation record is missing required boundary evidence: ${phrase}`);
  }
  const regressionGating = read("docs/REGRESSION_GATING.md");
  for (const phrase of ["not_evaluated", "--require-gate-evidence", "--fail-on-regression"]) {
    assert(regressionGating.includes(phrase), `regression-gating guide is missing required rule: ${phrase}`);
  }
  const exampleAnswers = JSON.parse(read("examples/answer-artifacts.example.json"));
  assert(exampleAnswers.schema_version === "1.0", "answer-artifact example must declare schema_version 1.0");
  assert(Array.isArray(exampleAnswers.answers) && exampleAnswers.answers.length > 0, "answer-artifact example lacks answers");
  assert(exampleAnswers.answers[0].claims.length > 0, "answer-artifact example lacks claims");
  const license = read("LICENSE");
  assert(license.startsWith("MIT License"), "LICENSE must be the MIT License text");
  assert(/Copyright \(c\) 2026/.test(license), "LICENSE lacks the project copyright line");

  const readme = read("README.md");
  for (const phrase of [
    "Local-first",
    "synthetic",
    "not affiliated",
    "not verified",
    "grounded-answer",
    "Tauri 2",
    "uv sync --extra dev",
    "pnpm --dir apps/app build",
    "EVALUATION_METHODOLOGY.md",
    "docs/QUALITY_SCORECARD.md",
  ]) {
    assert(readme.toLowerCase().includes(phrase.toLowerCase()), `README is missing expected guidance: ${phrase}`);
  }
  assert(!/\b(TODO|TBD|FIXME|PLACEHOLDER)\b/.test(readme), "README contains a placeholder");
  assert(readme.includes("[API_CAPABILITIES.md](API_CAPABILITIES.md)"), "README must link API_CAPABILITIES.md at repo root");
  assert(readme.includes("[EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md)"), "README must link evaluation methodology summary");

  const methodology = read("EVALUATION_METHODOLOGY.md");
  assert(methodology.includes("same_relevance_threshold") && methodology.includes("newest usable"), "methodology must document the relevance-threshold and usable-baseline fairness rules");
  assert(methodology.includes("zero gain") && methodology.includes("later hits are not promoted"), "methodology must document zero-gain duplicate and unmapped rank slots");
  assert(!methodology.includes("Mapped duplicates are removed after first occurrence."), "methodology must not carry the superseded duplicate-removal claim");
  assert(!read("README.md").includes("remove mapped duplicate hits after the first occurrence"), "README must not carry the superseded duplicate-removal claim");
  assert(
    !methodology.includes("No throughput/concurrency scaling is claimed"),
    "evaluation methodology must not deny observed throughput after the throughput feature",
  );
  assert(
    methodology.includes("Observed throughput is per provider") && methodology.includes("window_seconds"),
    "evaluation methodology must define observed throughput and its timing window",
  );
  assert(
    !methodology.includes("future LLM-judge uncertainty (not implemented)"),
    "evaluation methodology must not deny delivered judge uncertainty reporting",
  );
  const architecture = read("docs/ARCHITECTURE.md");
  for (const phrase of ["Local-first", "SQLite", "run_items", "comparability", "Markdown", "Tauri", "loopback"]) {
    assert(architecture.toLowerCase().includes(phrase.toLowerCase()), `ARCHITECTURE.md missing topic: ${phrase}`);
  }
  const features = read("docs/FEATURES.md");
  assert(features.includes("Verified") && features.includes("Planned") && features.includes("live unverified"), "FEATURES.md must distinguish verified, planned, and unverified work");
  const roadmap = read("docs/ROADMAP.md");
  for (const phrase of ["Phase 0", "Phase 1", "Phase 4", "Phase 5", "Grounded-answer", "not started"]) {
    assert(roadmap.toLowerCase().includes(phrase.toLowerCase()), `ROADMAP.md missing phase boundary: ${phrase}`);
  }
  const contribution = read("CONTRIBUTING.md");
  assert(contribution.includes("worked example") && contribution.includes("provider"), "CONTRIBUTING.md lacks methodology/provider review expectations");
  assert(contribution.includes("Code of Conduct"), "CONTRIBUTING must reference Code of Conduct");
  assert(contribution.includes("SECURITY.md"), "CONTRIBUTING must reference security reporting");
  const security = read("SECURITY.md");
  assert(security.includes("Reporting a vulnerability") && security.includes("bearer") && security.includes("redact"), "SECURITY.md missing reporting or control details");
  assert(security.includes("not a multi-tenant") || security.includes("not a multi-tenant service") || security.includes("not an audited"), "SECURITY.md should state its boundary honestly");

  const ci = read(".github/workflows/ci.yml");
  for (const phrase of ["ubuntu-latest", "windows-latest", "macos-latest", "uv sync --extra dev", "uv run pytest", "pnpm --dir apps/app", "playwright install", "verify-docs.mjs", "audit-dependencies.mjs"]) {
    assert(ci.includes(phrase), `CI workflow missing expected job step/detail: ${phrase}`);
  }
  for (const phrase of ["desktop:", "Tauri scaffold and desktop launcher gate", "node scripts/verify-desktop.mjs", "libwebkit2gtk-4.1-dev"]) {
    assert(ci.includes(phrase), `CI workflow missing desktop scaffold/launcher job detail: ${phrase}`);
  }
  const prTemplate = read(".github/PULL_REQUEST_TEMPLATE.md");
  assert(prTemplate.includes("Verification") && prTemplate.includes("tokens") && prTemplate.includes("Synthetic"), "PR template lacks verification/safety prompts");
  assert(/Do not paste|Do not include/.test(read(".github/ISSUE_TEMPLATE/bug_report.yml")), "Bug report template lacks credential warning");
  assert(read(".github/ISSUE_TEMPLATE/feature_request.yml").includes("Limitations"), "Feature request template lacks limitations prompt");

  const adrFiles = fs.readdirSync(path.join(repoRoot, "docs", "adr")).filter((name) => /^\d{4}-.*\.md$/.test(name));
  assert(adrFiles.length >= 4, `expected at least 4 architecture decision records, found ${adrFiles.length}`);
  for (const file of adrFiles) {
    const text = read(path.join("docs", "adr", file));
    assert(/^# ADR \d{4}:/m.test(text), `${file} lacks an ADR title`);
    assert(/Status: (Accepted|Proposed|Superseded)/.test(text), `${file} lacks an ADR status`);
    assert(/## Context/.test(text) && /## Decision/.test(text) && /## Consequences/.test(text), `${file} lacks ADR sections`);
  }

  const example = read("examples/local-benchmark.toml");
  assert(example.includes('provider = "local-bm25"') && example.includes("bootstrap_samples") && example.includes("dataset"), "example Tauri/benchmark config is incomplete");
  assert(example.includes("synthetic") || example.includes("Example"), "example config should describe its sample status");
  const docs = fs.readdirSync(path.join(repoRoot, "docs")).filter((name) => name.endsWith(".md"));
  for (const file of docs) {
    const text = read(path.join("docs", file));
    assert(text.length > 700, `docs/${file} is unexpectedly short`);
    assert(!/\b(TODO|TBD|FIXME|PLACEHOLDER)\b/.test(text), `docs/${file} contains an unresolved placeholder`);
  }
  for (const file of ["README.md", "CONTRIBUTING.md", "SECURITY.md", "EVALUATION_METHODOLOGY.md", "API_CAPABILITIES.md"]) {
    assert(!/\b(TODO|TBD|FIXME|PLACEHOLDER)\b/.test(read(file)), `${file} contains an unresolved placeholder`);
  }

  // Verify that local Markdown links resolve. This is intentionally scoped to
  // project-authored docs and excludes generated/dependency/build directories.
  const markdownFiles = new Set([
    "README.md",
    "CONTRIBUTING.md",
    "CODE_OF_CONDUCT.md",
    "SECURITY.md",
    "CHANGELOG.md",
    "EVALUATION_METHODOLOGY.md",
    "API_CAPABILITIES.md",
    "GATES.md",
    "scripts/README.md",
    "examples/README.md",
    "apps/desktop/README.md",
    "docs/screenshots/README.md",
  ]);
  for (const directory of ["docs", "scripts", "examples"]) {
    const walk = (current) => {
      for (const entry of fs.readdirSync(current, { withFileTypes: true })) {
        const full = path.join(current, entry.name);
        if (entry.isDirectory()) walk(full);
        else if (entry.name.endsWith(".md")) markdownFiles.add(path.relative(repoRoot, full).split(path.sep).join("/"));
      }
    };
    walk(path.join(repoRoot, directory));
  }
  const linkPattern = /\[[^\]]*\]\(([^)\s]+)(?:\s+"[^"]*")?\)/g;
  let localLinksChecked = 0;
  const brokenLinks = [];
  for (const relativeFile of markdownFiles) {
    const text = read(relativeFile);
    for (const match of text.matchAll(linkPattern)) {
      const rawTarget = match[1];
      if (/^(?:https?:|mailto:|#)/i.test(rawTarget)) continue;
      const target = rawTarget.split("#")[0];
      if (!target) continue;
      localLinksChecked += 1;
      let decoded = target;
      try {
        decoded = decodeURIComponent(target);
      } catch {
        // An unparseable percent sequence will fail the existence check below.
      }
      const resolved = path.resolve(path.dirname(path.join(repoRoot, relativeFile)), decoded);
      if (!fs.existsSync(resolved)) brokenLinks.push(`${relativeFile} -> ${rawTarget}`);
    }
  }
  assert(localLinksChecked >= 50, `Markdown link checker found only ${localLinksChecked} local links; parser may be broken`);
  assert(brokenLinks.length === 0, `broken local Markdown links:\n${brokenLinks.join("\n")}`);

  const projectDocCount = requiredFiles.length + adrFiles.length;
  console.log(`  ✓ ${requiredFiles.length} required files, ${adrFiles.length} ADRs, CI workflow, templates, examples, and ${docs.length} docs/*.md files checked`);
  console.log(`  ✓ ${localLinksChecked} local Markdown links resolve across ${markdownFiles.size} project-authored Markdown files`);
  console.log(`  ✓ ${projectDocCount} project document/artifact paths are present and non-empty`);
  finish("project documentation verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}
