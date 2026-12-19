import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";
import { assert, finish, repoRoot, run } from "./lib/verify.mjs";

try {
  run("Build production UI for the bundle budget", "pnpm", ["--dir", "apps/app", "build"]);

  const dist = path.join(repoRoot, "apps/app", "dist");
  const html = fs.readFileSync(path.join(dist, "index.html"), "utf8");
  const scriptSource = html.match(/<script[^>]+src="([^"]+\.js)"/)?.[1];
  assert(scriptSource, "index.html has no module entry script");
  const entryPath = path.join(dist, scriptSource.replace(/^\//, ""));
  assert(fs.existsSync(entryPath), `entry chunk is missing: ${entryPath}`);
  const entry = fs.readFileSync(entryPath);
  const entryGzip = zlib.gzipSync(entry, { level: 9 });
  const dynamicImports = new Set(
    [...entry.toString("utf8").matchAll(/import\("\.\/([^"?]+\.js)"\)/g)].map((match) => match[1]),
  );
  const chunkNames = fs
    .readdirSync(path.join(dist, "assets"))
    .filter((name) => name.endsWith(".js"));

  console.log(
    `  entry chunk ${path.basename(entryPath)}: ${(entry.length / 1000).toFixed(2)} kB raw, ` +
      `${(entryGzip.length / 1000).toFixed(2)} kB gzip`,
  );
  console.log(`  ${dynamicImports.size} route/page chunks dynamically imported; ${chunkNames.length} JS chunk files built`);

  assert(entry.length <= 600_000, `UI entry chunk exceeds 600 kB raw budget: ${entry.length} bytes`);
  assert(entryGzip.length <= 170_000, `UI entry chunk exceeds 170 kB gzip budget: ${entryGzip.length} bytes`);
  assert(dynamicImports.size >= 10, `expected at least 10 lazy page chunks, found ${dynamicImports.size}`);
  finish("bundle budget verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}
