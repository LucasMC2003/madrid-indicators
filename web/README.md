# Web — public map of hospital accessibility (stage 3)

Next.js static export reading one pinned public data version (`data-version.json`, `docs/DATA_PRODUCT.md`).
Contracts, ownership and commands: [`CONTRACTS.md`](CONTRACTS.md). Design: [`../DESIGN.md`](../DESIGN.md).

## Use it locally with the real data (current mode)
Author decision 2026-12-03: the site is a personal, non-commercial app used locally. There is no public
deployment, and `docs/RELEASE.md` (Cloudflare) is on hold. Paths are relative to `Engine/`; data lives in
`../data/` (outside the repository).

1. Export a data version. Run this once per engine run; a version folder is immutable, so a re-export needs a
   new label, e.g. with a `-2` suffix:
   ```bash
   OMP_NUM_THREADS=1 uv run engine export --version 20261202-695578a26ee9-2
   ```
2. Build the site against that version and the local basemap. Run from `web/`; `sync-data` copies the version,
   the basemap and its glyphs into `public/data/`:
   ```bash
   DATA_DIR=../../data/public DATA_VERSION=20261202-695578a26ee9-2 BASEMAP_FILE=../../data/basemap/madrid-20261201.pmtiles pnpm build
   ```
3. Serve the static build with HTTP Range support, which PMTiles needs; `python -m http.server` does not
   support ranges:
   ```bash
   pnpm serve
   ```
   Then open http://localhost:4173/.

Without the variables, `pnpm build` uses the committed fixture (`fixtures/data`, two municipalities), which
is what the unit and E2E tests expect. Rebuild without them before `pnpm test:e2e`.
