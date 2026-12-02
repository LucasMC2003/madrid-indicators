"""Runtime settings, read from environment variables prefixed with ``ENGINE_``."""

from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Engine/src/engine/config.py -> parents[2] is the repository, parents[3] the folder that holds data/
_REPO_ROOT = Path(__file__).resolve().parents[2]
_PROJECT_ROOT = _REPO_ROOT.parent
TARGET_EPSG = 25830
TARGET_CRS = f"EPSG:{TARGET_EPSG}"


class DataDirError(FileNotFoundError):
    """Raised when the configured raw data directory is missing."""


@dataclass(frozen=True)
class SourceLayout:
    """Canonical location of each raw source, relative to ``raw/`` (one tree per source)."""

    cat_urban: str = "28_U_17012025_CAT_descomprimidos"
    cat_rustic: str = "28_R_17012025_CAT_descomprimidos"
    parcels_shp: str = "28_UA_17012025_SHP"
    municipalities: str = "muni2024/muni2024.shp"
    census_sections: str = "secc2024/secc2024.shp"
    censo: str = "Censo_2021.csv"
    padron: str = "ine_poblacion_municipal/poblacion.csv"
    hospitals: str = "hospital/hospital.shp"
    health_centres: str = "centrossalud/centrosalud.shp"
    pharmacies: str = "farmacias/farmacias.shp"
    public_schools: str = "ceduca_t/educapu/educapu.shp"
    private_schools: str = "ceduca_t/educapr/educapr.shp"
    hospital_cnh: str = "hospital_capacity/cnh_2025/CNH_2025.xlsx"
    zbs: str = "zbs/zonas_basicas_salud/zonas_basicas_salud.shp"
    health_registry: str = (
        "hospital_capacity/cm_centros_sanitarios/centros_servicios_establecimientos_sanitarios_2026-12-01.csv"
    )


class Settings(BaseSettings):
    """Locations of the data layers.

    ``ENGINE_DATA_DIR`` overrides the default ``<project>/data`` folder, which contains
    ``raw/`` (immutable downloads), ``silver/`` (canonical tables) and ``manifests/``.
    Curated reference files live in the repository (``reference/``).
    """

    model_config = SettingsConfigDict(env_prefix="ENGINE_")

    data_dir: Path = _PROJECT_ROOT / "data"
    reference_dir: Path = _REPO_ROOT / "reference"

    @cached_property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"

    @cached_property
    def silver_dir(self) -> Path:
        return self.data_dir / "silver"

    @cached_property
    def public_dir(self) -> Path:
        """Immutable public data versions written by ``engine export`` (docs/DATA_PRODUCT.md)."""
        return self.data_dir / "public"

    @cached_property
    def manifest_dir(self) -> Path:
        return self.data_dir / "manifests"

    @cached_property
    def sources(self) -> SourceLayout:
        return SourceLayout()

    def raw(self, relative: str) -> Path:
        """Absolute path of a raw source given its layout entry."""
        return self.raw_dir / relative

    def require_raw_dir(self) -> Path:
        """Return the raw data directory or fail with an actionable message."""
        if not self.raw_dir.is_dir():
            raise DataDirError(
                f"Raw data directory not found: {self.raw_dir}. "
                "Set ENGINE_DATA_DIR to the folder that contains raw/ (see docs/DATA.md)."
            )
        return self.raw_dir
