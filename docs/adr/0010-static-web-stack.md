# ADR-0010: Static web stack — Next.js static export, MapLibre + PMTiles on R2, OSM basemap

**Date**: 2026-12-02
**Status**: accepted
**Deciders**: Claude; accepted by the author on 2026-12-02

## Context
MVP for public administrations, no accounts or API (author decision); hosting must be static and near-zero cost.
The site must be accessible (WCAG 2.2 AA) and printable, so key content cannot live only inside a WebGL map.

## Decision
- Next.js with static export, TypeScript strict, Tailwind + shadcn/ui, pnpm; one pre-rendered fact-sheet page per
  municipality (`generateStaticParams`); MapLibre GL JS loaded client-only via dynamic import, `pmtiles` protocol.
- Data: PMTiles + JSON + CSV built by `engine export` (tippecanoe, pinned, Docker in CI), immutable folders per
  version on Cloudflare R2 behind a custom domain; site on Cloudflare Pages.
- Basemap: Protomaps (OpenStreetMap data, "© OpenStreetMap contributors", ODbL) served as PMTiles from the same
  bucket; IGN/CNIG (CC BY 4.0) as the alternative if an official Spanish basemap is preferred.
- Types: JSON Schema generated from pydantic models in Python → TypeScript (`json-schema-to-typescript`).

## Alternatives Considered
### Astro with a React map island
- **Pros**: less JavaScript by default.
- **Cons**: fewer React patterns for the planned shadcn/ui components and team skills.
- **Why not**: Next.js static export with a lazy map chunk meets the 150 KB initial budget.
### PostGIS + FastAPI + Martin
- **Why not**: server and cost not justified without accounts, API or what-if in the MVP (stage 3b).

## Consequences
- Positive: zero servers, cacheable forever per version, printable/linkable fact sheets.
- Negative: what-if scenarios need client-side computation (T9). Risk: tippecanoe as a native build tool (pinned in Docker).
