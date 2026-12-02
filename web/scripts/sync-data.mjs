// Copy the pinned data version (and the basemap, when available) into public/data for local builds,
// dev and tests. Production serves data from R2 (NEXT_PUBLIC_DATA_BASE_URL set): nothing is copied.
import { cpSync, existsSync, mkdirSync, readFileSync, rmSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const version = process.env.DATA_VERSION ?? JSON.parse(readFileSync(path.join(root, "data-version.json"), "utf8")).version;
const dataDir = path.resolve(root, process.env.DATA_DIR ?? "fixtures/data");
const source = path.join(dataDir, version);
if (!existsSync(path.join(source, "manifest.json"))) {
  console.error(`sync-data: no manifest at ${source} (set DATA_DIR / DATA_VERSION)`);
  process.exit(1);
}
const target = path.join(root, "public", "data");
rmSync(target, { recursive: true, force: true });
if (process.env.NEXT_PUBLIC_DATA_BASE_URL) {
  console.log("sync-data: remote data base URL set, nothing copied");
  process.exit(0);
}
mkdirSync(target, { recursive: true });
cpSync(source, path.join(target, version), { recursive: true });
const basemap = process.env.BASEMAP_FILE;
if (basemap && existsSync(basemap)) {
  mkdirSync(path.join(target, "basemap"), { recursive: true });
  cpSync(basemap, path.join(target, "basemap", "basemap.pmtiles"));
  // Self-hosted label glyphs (Noto Sans, OFL 1.1) live next to the basemap file, in glyphs/<fontstack>/<range>.pbf.
  const glyphs = path.join(path.dirname(basemap), "glyphs");
  if (existsSync(glyphs)) cpSync(glyphs, path.join(target, "basemap", "glyphs"), { recursive: true });
}
console.log(`sync-data: ${version} -> public/data${basemap && existsSync(basemap) ? " (+ basemap)" : ""}`);
