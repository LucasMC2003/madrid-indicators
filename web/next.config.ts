import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import type { NextConfig } from "next";

// Frozen contract (stage 3 T3): one pinned data version per build (docs/DATA_PRODUCT.md).
const pinned = JSON.parse(readFileSync(path.join(__dirname, "data-version.json"), "utf8")) as {
  version: string;
};
const version = process.env.DATA_VERSION ?? pinned.version;
const basemapSynced = existsSync(path.join(__dirname, "public", "data", "basemap", "basemap.pmtiles"));
const glyphsSynced = existsSync(path.join(__dirname, "public", "data", "basemap", "glyphs"));

const nextConfig: NextConfig = {
  output: "export",
  trailingSlash: true,
  images: { unoptimized: true },
  reactStrictMode: true,
  poweredByHeader: false,
  env: {
    NEXT_PUBLIC_DATA_VERSION: version,
    NEXT_PUBLIC_DATA_BASE_URL: process.env.NEXT_PUBLIC_DATA_BASE_URL ?? "/data",
    NEXT_PUBLIC_BASEMAP_URL:
      process.env.NEXT_PUBLIC_BASEMAP_URL ?? (basemapSynced ? "/data/basemap/basemap.pmtiles" : ""),
    NEXT_PUBLIC_GLYPHS_URL:
      process.env.NEXT_PUBLIC_GLYPHS_URL ?? (glyphsSynced ? "/data/basemap/glyphs/{fontstack}/{range}.pbf" : ""),
  },
  turbopack: {
    rules: {
      "*.css": { loaders: ["@tailwindcss/turbopack"], as: "*.css" },
    },
  },
};

export default nextConfig;
