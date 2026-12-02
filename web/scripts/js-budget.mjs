// Initial JavaScript budget (plan stage 3 T7, ADR-0010): gzip size of every script a pre-rendered route loads
// before any interaction (<script src> in its HTML, deduplicated, `nomodule` excluded). Lazy chunks (MapLibre) are
// not counted.
// Usage: node scripts/js-budget.mjs [outDir] [budgetBytes]   (exit 1 when a route is over budget)
import { readFileSync, readdirSync, statSync } from "node:fs";
import path from "node:path";
import { gzipSync } from "node:zlib";

// Official limit 220 KiB (author decision 2026-12-02: try 150, accept 220; ADR-0010). The framework alone is ~132 KiB.
const DEFAULT_BUDGET = 220 * 1024;
const outDir = path.resolve(process.argv[2] ?? "out");
const budget = Number(process.argv[3] ?? process.env.JS_BUDGET_BYTES ?? DEFAULT_BUDGET);
const GZIP_LEVEL = 9;

/** Every index.html under outDir, as route paths. */
function routes(dir, prefix = "/") {
  const found = [];
  for (const name of readdirSync(dir)) {
    const full = path.join(dir, name);
    if (statSync(full).isDirectory()) {
      if (name === "_next" || name === "data") continue;
      found.push(...routes(full, `${prefix}${name}/`));
    } else if (name === "index.html") {
      found.push(prefix);
    }
  }
  return found;
}

const gzCache = new Map();
function gzipSize(src) {
  if (!gzCache.has(src)) {
    const file = path.join(outDir, decodeURIComponent(src.split("?")[0]));
    gzCache.set(src, gzipSync(readFileSync(file), { level: GZIP_LEVEL }).length);
  }
  return gzCache.get(src);
}

let failed = false;
const rows = [];
for (const route of routes(outDir)) {
  const html = readFileSync(path.join(outDir, route, "index.html"), "utf8");
  // `nomodule` scripts (Next's legacy polyfills) are never fetched by the module-capable browsers we support.
  const tags = [...html.matchAll(/<script([^>]*)\ssrc="([^"]+)"([^>]*)>/g)].filter((m) => !/nomodule/i.test(m[1] + m[3]));
  const scripts = [...new Set(tags.map((m) => m[2]))].filter((s) => s.startsWith("/"));
  const total = scripts.reduce((sum, src) => sum + gzipSize(src), 0);
  const over = total > budget;
  failed ||= over;
  rows.push(`${over ? "OVER" : "ok  "} ${String(total).padStart(8)} B gz  ${scripts.length} scripts  ${route}`);
}
console.log(rows.sort().join("\n"));
console.log(`budget ${budget} B gz (${(budget / 1024).toFixed(0)} KiB)`);
process.exit(failed ? 1 : 0);
