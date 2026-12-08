# Release runbook — "Alcance" (plan stage 3, T8)

> **On hold (author decision 2026-12-03):** for now the site is a personal, non-commercial app used locally
> only. No Cloudflare and no public deployment; T8 stays as prepared. Local use: `web/README.md`,
> "Use it locally with the real data".

Static site on **Cloudflare Pages**, data on **Cloudflare R2** behind a custom domain. Nothing here has been run:
the author creates the accounts, sets every secret and runs the release. Agents never handle credentials.

**Do not release yet.** Public release is blocked until every item of the [pre-release checklist](#pre-release-checklist)
is done (plan decisions 1–2 and 6, 2026-12-02).

## Layout

| What | Where | Cache |
|---|---|---|
| Web (`web/out/`, `next build` static export) | Cloudflare Pages project, e.g. `alcance.<domain>` | Pages default; `/_next/static/*` immutable |
| Data version `data/public/<version>/` (13 MB for the region) | R2 bucket under `<version>/`, served at `https://data.<domain>/<version>/…` | `public, max-age=31536000, immutable` |
| Basemap `madrid-20261201.pmtiles` + `glyphs/` (56 MB together) | R2 `basemap/…` | `public, max-age=31536000, immutable` (the file name carries the date) |

Data folders are immutable (ADR-0009, `docs/DATA_PRODUCT.md`): a new export is a new `<version>`, never an overwrite.
A web build pins exactly one version (`web/data-version.json` or `DATA_VERSION`), so a rollback is a Pages rollback.

Use a **custom domain for R2**, not `r2.dev`: `r2.dev` is rate-limited, is not meant for production and does not
cache at the edge.

## One-time setup (author)

1. Cloudflare account, a zone for `<domain>`, an R2 bucket (e.g. `alcance-data`) with the custom domain
   `data.<domain>` attached.
2. R2 CORS policy on the bucket (PMTiles reads byte ranges from the browser):
   ```json
   [
     {
       "AllowedOrigins": ["https://alcance.<domain>"],
       "AllowedMethods": ["GET", "HEAD"],
       "AllowedHeaders": ["Range", "If-None-Match"],
       "ExposeHeaders": ["Content-Length", "Content-Range", "Accept-Ranges", "ETag"],
       "MaxAgeSeconds": 86400
     }
   ]
   ```
   Add `http://localhost:4173` only on a staging bucket, never in production.
3. A Pages project (direct upload). If GitHub Actions is to deploy later, store `CLOUDFLARE_API_TOKEN`
   (Pages:Edit only) and `CLOUDFLARE_ACCOUNT_ID` as repository secrets. The current `ci.yml` never deploys.

## Release steps

1. **Export** the region data version (engine, local):
   `OMP_NUM_THREADS=1 uv run engine export --version <YYYYMMDD>-<run_id>` → `../data/public/<version>/`.
   Check the manifest checksums and `docs/DATA_PRODUCT.md` (counts, class breaks).
2. **Upload data** to R2 under `<version>/` with the cache header on every object, for example with rclone:
   `rclone copy ../data/public/<version> r2:alcance-data/<version> --header-upload "Cache-Control: public, max-age=31536000, immutable"`
   (and the same for `../data/basemap/` → `basemap/` the first time). Set `Content-Type` for `.pmtiles`
   to `application/octet-stream` and for `.pbf` to `application/x-protobuf`. Never compress `.pmtiles`
   (range requests must return the raw bytes).
3. **Verify ranges and CORS**:
   `curl -sI -H "Origin: https://alcance.<domain>" -H "Range: bytes=0-511" https://data.<domain>/<version>/tiles/indicators.pmtiles`
   → `206`, `Content-Range`, `Access-Control-Allow-Origin`, `Cache-Control: … immutable`.
4. **Build the web** against that version (from `web/`):
   ```bash
   DATA_DIR=../../data/public DATA_VERSION=<version> \
   NEXT_PUBLIC_DATA_BASE_URL=https://data.<domain> \
   NEXT_PUBLIC_BASEMAP_URL=https://data.<domain>/basemap/madrid-20261201.pmtiles \
   NEXT_PUBLIC_GLYPHS_URL='https://data.<domain>/basemap/glyphs/{fontstack}/{range}.pbf' \
   pnpm build && pnpm budget:js
   ```
   `DATA_DIR` feeds the pre-rendered pages (fact sheets, tables); with `NEXT_PUBLIC_DATA_BASE_URL` set,
   `sync-data` copies nothing into `public/`. Pin the version in `web/data-version.json` and commit it.
5. **Headers**: add `web/out/_headers` (Pages) before upload:
   ```text
   /_next/static/*
     Cache-Control: public, max-age=31536000, immutable
   /*
     Content-Security-Policy: default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; connect-src 'self' https://data.<domain>; worker-src 'self' blob:; child-src blob:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'
     Referrer-Policy: strict-origin-when-cross-origin
     X-Content-Type-Options: nosniff
     Permissions-Policy: geolocation=(), camera=(), microphone=()
   ```
   `worker-src blob:` is required: the MapLibre worker starts from a blob URL (`web/src/features/map/engine.ts`).
   `script-src 'unsafe-inline'` is required by the inline RSC payload of the Next static export.
   Check the policy on the preview (step 7): no CSP errors in the console.
6. **Deploy** `web/out/` to a Pages preview: `wrangler pages deploy out --project-name alcance --branch preview`.
7. **Smoke test the preview**: map with basemap and labels, search «alcorcon», a hospital by name, a fact sheet,
   `/datos/` CSV links, `/accesibilidad/`; Lighthouse on the preview URL with the assertions of
   `web/lighthouserc.json`.
8. **Promote** to production (`--branch main`), tag the commit `release-<version>` and record it in the plan.

Rollback: promote the previous Pages deployment; the previous data version stays in R2 (never deleted).

## Pre-release checklist

- [ ] Catastro: access date filled in `docs/LICENSING.md` and in the attribution (`src/engine/export/metadata.py`);
      optional DGC query sent by the author (draft in `docs/LICENSING.md`).
- [x] T0c done: K-means/SCHAC2 cover Madrid (28079); region version `20261202-695578a26ee9-2` (2026-12-02).
- [x] Contact email of the accessibility statement confirmed by the author (2026-12-03, the repository's
      address; `web/src/copy/es/content.json`, `accessibility.sections.contact.email`). Changed on 2026-12-09
      to the GitHub noreply address before making the repository public (author decision).
- [ ] A GitHub noreply address does not receive mail: before a public deployment, give the accessibility
      statement a contact channel that answers (RD 1112/2018 art. 10.2.b), e.g. a dedicated mailbox or the
      repository's issues.
- [ ] INE, Comunidad de Madrid and CNH reuse terms re-checked on release day (`docs/LICENSING.md`).
- [ ] CI green on the release commit (engine, web, Lighthouse).
- [ ] Known accessibility limitations (plan decision log, T7) listed in the accessibility statement.
