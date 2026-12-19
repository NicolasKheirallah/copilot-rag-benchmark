import fs from "node:fs";
import path from "node:path";
import { assert, finish, repoRoot } from "./lib/verify.mjs";

const documents = [
  "API_CAPABILITIES.md",
  "API_LIMITATIONS.md",
  "RETRIEVAL_PROVIDERS.md",
  "EVALUATION_METHODOLOGY.md",
  "COMPETITIVE_ANALYSIS.md",
  "LICENSING_AND_COST.md",
  "FLUENT_DESIGN.md",
  "FEASIBILITY_REPORT.md",
];

try {
  const officialSourceDomains = [
    "learn.microsoft.com",
    "fluent2.microsoft.design",
    "v2.tauri.app",
    "www.w3.org",
    "www.sqlite.org",
    "github.com",
    "arxiv.org",
    "trec.nist.gov",
  ];
  const placeholders = /\b(TODO|TBD|FIXME|PLACEHOLDER|XXX)\b/;
  for (const name of documents) {
    const file = path.join(repoRoot, "docs", "research", name);
    assert(fs.existsSync(file), `missing Phase 0 research document docs/research/${name}`);
    const text = fs.readFileSync(file, "utf8");
    assert(text.length > 2500, `${name} is unexpectedly short (${text.length} characters)`);
    assert(/^# /m.test(text), `${name} is missing a Markdown title`);
    assert(/Research date:\*\*\s*2026-12-18/.test(text), `${name} lacks the recorded research date`);
    assert(/https:\/\//.test(text), `${name} has no official source links`);
    assert(
      officialSourceDomains.some((domain) => text.includes(domain)),
      `${name} does not cite any recognized official documentation domain`,
    );
    assert(/sources?|references?|evidence/i.test(text), `${name} does not identify its evidence basis`);
    assert(!placeholders.test(text), `${name} still contains an unresolved placeholder`);
    assert(!/\[\s*TODO/i.test(text), `${name} still contains an unresolved TODO`);
    console.log(`  ✓ docs/research/${name} (${text.split("\n").length} lines, ${text.length} characters)`);
  }
  assert(documents.length === 8, "the Phase 0 research set must contain exactly eight documents");
  finish("research document verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}
