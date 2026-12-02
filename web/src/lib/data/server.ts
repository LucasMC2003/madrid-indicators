/**
 * Build-time data loader (Server Components, generateStaticParams). FROZEN contract (stage 3 T3).
 * Reads the pinned data version from DATA_DIR (default: the committed fixture) — never at runtime.
 */
import "server-only";
import { readFileSync } from "node:fs";
import path from "node:path";
import type { FactSheet } from "@/types/generated/fact-sheet";
import type { Manifest } from "@/types/generated/manifest";
import type { SearchIndex } from "@/types/generated/search-index";
import { DATA_VERSION } from "../config";

const CMUN = /^28\d{3}$/;

function versionDir(): string {
  const base = path.resolve(process.cwd(), process.env.DATA_DIR ?? "fixtures/data");
  return path.join(base, DATA_VERSION);
}

function readJson<T>(relative: string): T {
  return JSON.parse(readFileSync(path.join(versionDir(), relative), "utf8")) as T;
}

let manifestCache: Manifest | null = null;

export function getManifest(): Manifest {
  manifestCache ??= readJson<Manifest>("manifest.json");
  if (manifestCache.version !== DATA_VERSION) {
    throw new Error(`manifest version ${manifestCache.version} does not match pinned ${DATA_VERSION}`);
  }
  return manifestCache;
}

export function listMunicipalities(): string[] {
  return [...getManifest().municipalities].sort();
}

export function getFactSheet(cmun: string): FactSheet {
  if (!CMUN.test(cmun)) throw new Error(`invalid municipality code ${JSON.stringify(cmun)}`);
  if (!listMunicipalities().includes(cmun)) throw new Error(`municipality ${cmun} is not in data version ${DATA_VERSION}`);
  return readJson<FactSheet>(path.join("sheets", "municipalities", `${cmun}.json`));
}

export function getSearchIndex(): SearchIndex {
  return readJson<SearchIndex>(path.join("index", "search.json"));
}
