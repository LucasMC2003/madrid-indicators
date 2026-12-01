"""Stage 1 pipeline: raw sources -> validated canonical tables (ADR-0003).

Every table is an *asset*: a pure build function with declared dependencies that returns a
DataFrame. Only :func:`run_ingest` writes (through ``engine.io``), records the manifest and runs the
cross-table checks, so the assets can later be wrapped by an orchestrator such as Dagster.
"""

import logging
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

import pandas as pd

from engine import checks
from engine.config import DataDirError, Settings
from engine.io import write_table
from engine.manifest import Manifest
from engine.schemas import Partitioning, get_spec
from engine.sources import boundaries, cadastre_cat, cadastre_shp, census, facilities

logger = logging.getLogger(__name__)

CROSSWALK_FILE = "hospital_cnh_crosswalk.csv"


@dataclass
class Context:
    """Inputs shared by the build functions of one run."""

    settings: Settings
    manifest: Manifest
    built: dict[tuple[str, str | None], pd.DataFrame] = field(default_factory=dict)

    def raw(self, relative: str) -> Path:
        path = self.settings.raw(relative)
        self.manifest.add_source(path)
        return path

    def table(self, name: str, cmun: str | None = None) -> pd.DataFrame:
        spec = get_spec(name)
        return self.built[(name, cmun if spec.partitioning == "cmun" else None)]

    @cached_property
    def cat_files(self) -> pd.DataFrame:
        """DGC ↔ INE index of every CAT file (urban and rustic)."""
        layout = self.settings.sources
        folders = [self.settings.raw(folder) for folder in (layout.cat_urban, layout.cat_rustic)]
        missing = [folder for folder in folders if not folder.is_dir()]
        if missing:
            raise DataDirError(f"CAT folder not found: {', '.join(map(str, missing))} (see docs/DATA.md)")
        return pd.concat([cadastre_cat.municipality_codes(f) for f in folders], ignore_index=True)

    def cat_files_for(self, cmun: str) -> pd.DataFrame:
        files = self.cat_files[self.cat_files["ine"] == cmun]
        if files.empty:
            raise KeyError(f"No CAT files for municipality {cmun}")
        return files

    def dgc_for(self, cmun: str) -> str:
        return str(self.cat_files_for(cmun)["dgc"].iloc[0])


Build = Callable[[Context, str | None], pd.DataFrame]


@dataclass(frozen=True)
class Asset:
    name: str
    partitioning: Partitioning
    build: Build
    depends_on: tuple[str, ...] = ()


# --- region assets ----------------------------------------------------------------------------


def _municipalities(ctx: Context, _: str | None) -> pd.DataFrame:
    return boundaries.read_municipalities(ctx.raw(ctx.settings.sources.municipalities))


def _census_sections(ctx: Context, _: str | None) -> pd.DataFrame:
    return boundaries.read_census_sections(ctx.raw(ctx.settings.sources.census_sections))


def _section_population(ctx: Context, _: str | None) -> pd.DataFrame:
    return census.read_section_population(ctx.raw(ctx.settings.sources.censo))


def _municipal_population(ctx: Context, _: str | None) -> pd.DataFrame:
    layout = ctx.settings.sources
    return census.read_municipal_population(ctx.raw(layout.censo), ctx.raw(layout.padron))


def _facilities(ctx: Context, _: str | None) -> pd.DataFrame:
    layout = ctx.settings.sources
    crosswalk = ctx.settings.reference_dir / CROSSWALK_FILE
    ctx.manifest.add_source(crosswalk)
    sources = facilities.FacilitySources(
        hospitals=ctx.raw(layout.hospitals),
        health_centres=ctx.raw(layout.health_centres),
        pharmacies=ctx.raw(layout.pharmacies),
        public_schools=ctx.raw(layout.public_schools),
        private_schools=ctx.raw(layout.private_schools),
        hospital_cnh=ctx.raw(layout.hospital_cnh),
        health_registry=ctx.raw(layout.health_registry),
        hospital_crosswalk=crosswalk,
    )
    table, report = facilities.read_facilities(sources)
    ctx.manifest.reports["facilities"] = report
    return table


# --- municipal assets -------------------------------------------------------------------------


def _parse_cat(ctx: Context, cmun: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    key = ("_cat", cmun)
    if key not in ctx.built:
        parsed = [cadastre_cat.parse_cat(row.path, cmun) for row in ctx.cat_files_for(cmun).itertuples()]
        for row in ctx.cat_files_for(cmun).itertuples():
            ctx.manifest.add_source(row.path)
        ctx.built[key] = (
            pd.concat([p for p, _ in parsed], ignore_index=True),
            pd.concat([u for _, u in parsed], ignore_index=True),
        )
    return ctx.built[key]


def _cadastral_parcels(ctx: Context, cmun: str | None) -> pd.DataFrame:
    return _parse_cat(ctx, _require(cmun))[0]


def _cadastral_units(ctx: Context, cmun: str | None) -> pd.DataFrame:
    return _parse_cat(ctx, _require(cmun))[1]


def _parcel_attributes(ctx: Context, cmun: str | None) -> pd.DataFrame:
    cmun = _require(cmun)
    return cadastre_cat.derive_parcel_attributes(
        ctx.table("cadastral_parcels", cmun), ctx.table("cadastral_units", cmun)
    )


def _parcels(ctx: Context, cmun: str | None) -> pd.DataFrame:
    cmun = _require(cmun)
    dgc = ctx.dgc_for(cmun)
    zip_path = cadastre_shp.find_parcel_zip(ctx.settings.raw(ctx.settings.sources.parcels_shp), dgc)
    ctx.manifest.add_source(zip_path)
    return cadastre_shp.read_parcels(zip_path, dgc=dgc, cmun=cmun)


def _parcel_sections(ctx: Context, cmun: str | None) -> pd.DataFrame:
    cmun = _require(cmun)
    sections = ctx.table("census_sections")
    return cadastre_shp.overlay_parcel_sections(
        ctx.table("parcels", cmun), sections[sections["cmun"] == cmun]
    )


def _require(cmun: str | None) -> str:
    if cmun is None:
        raise ValueError("municipal asset built without cmun")
    return cmun


ASSETS: tuple[Asset, ...] = (
    Asset("municipalities", "region", _municipalities),
    Asset("census_sections", "region", _census_sections),
    Asset("section_population", "region", _section_population),
    Asset("municipal_population", "region", _municipal_population),
    Asset("facilities", "region", _facilities),
    Asset("cadastral_parcels", "cmun", _cadastral_parcels),
    Asset("cadastral_units", "cmun", _cadastral_units),
    Asset("parcel_attributes", "cmun", _parcel_attributes, ("cadastral_parcels", "cadastral_units")),
    Asset("parcels", "cmun", _parcels),
    Asset("parcel_sections", "cmun", _parcel_sections, ("census_sections", "parcels")),
)


def run_ingest(cmuns: Iterable[str], settings: Settings | None = None) -> Path:
    """Build region tables and the municipal tables of ``cmuns``; return the manifest path.

    The manifest is always written: ``status`` is ``complete`` or ``failed`` (with the error and the
    tables written before the failure), so stage 2 can tell which runs produced consistent tables.
    """
    settings = settings or Settings()
    settings.require_raw_dir()
    cmuns = sorted(set(cmuns))
    ctx = Context(settings=settings, manifest=Manifest(settings=settings, cmuns=cmuns))
    for cmun in cmuns:
        ctx.cat_files_for(cmun)  # fail on unknown municipalities before writing anything

    try:
        for asset in ASSETS:
            if asset.partitioning == "region":
                _materialize(ctx, asset, None)
        ctx.manifest.checks.extend(_region_checks(ctx, cmuns))
        for cmun in cmuns:
            ctx.manifest.checks.extend(_ingest_municipality(ctx, cmun))
        ctx.manifest.status = "complete"
    except Exception as error:
        ctx.manifest.status = "failed"
        ctx.manifest.error = f"{type(error).__name__}: {error}"
        raise
    finally:
        path = ctx.manifest.write()
        logger.info("Manifest (%s) written to %s", ctx.manifest.status, path)
    return path


def _ingest_municipality(ctx: Context, cmun: str) -> list[checks.CheckResult]:
    """Build, write and check one municipality, then release its frames (bounded memory)."""
    for asset in ASSETS:
        if asset.partitioning == "cmun":
            _materialize(ctx, asset, cmun)
    results = _municipal_checks(ctx, cmun)
    for key in [key for key in ctx.built if key[1] == cmun]:
        del ctx.built[key]
    return results


def _materialize(ctx: Context, asset: Asset, cmun: str | None) -> None:
    spec = get_spec(asset.name)
    logger.info("Building %s%s", asset.name, f" [{cmun}]" if cmun else "")
    frame = asset.build(ctx, cmun)
    path = write_table(frame, spec, cmun=cmun, settings=ctx.settings)
    ctx.built[(asset.name, cmun)] = frame
    ctx.manifest.add_table(spec, cmun, len(frame), path)


def _region_checks(ctx: Context, cmuns: list[str]) -> list[checks.CheckResult]:
    return _logged(
        [
            checks.section_vintage(
                ctx.table("section_population"), ctx.table("census_sections"), cmuns=cmuns
            ),
            checks.facility_municipalities(ctx.table("facilities"), ctx.table("municipalities")),
        ]
    )


def _municipal_checks(ctx: Context, cmun: str) -> list[checks.CheckResult]:
    parcels, cat = ctx.table("parcels", cmun), ctx.table("cadastral_parcels", cmun)
    return _logged(
        [
            checks.refcat_match(cmun, parcels, cat),
            checks.cat_point_in_parcel(cmun, parcels, cat),
            checks.dwellings_with_geometry(cmun, ctx.table("parcel_attributes", cmun), parcels),
            checks.parcel_section_coverage(cmun, parcels, ctx.table("parcel_sections", cmun)),
        ]
    )


def _logged(results: list[checks.CheckResult]) -> list[checks.CheckResult]:
    for result in results:
        log = logger.info if result.ok else logger.warning
        log("Check %s: %s %s", result.name, "ok" if result.ok else "ATTENTION", result.metrics)
    return results
