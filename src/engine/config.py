"""Runtime settings, read from environment variables prefixed with ``ENGINE_``."""

from functools import cached_property
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Engine/src/engine/config.py -> Engine/.. is the project folder that holds data/
_PROJECT_ROOT = Path(__file__).resolve().parents[3]
TARGET_EPSG = 25830
TARGET_CRS = f"EPSG:{TARGET_EPSG}"


class DataDirError(FileNotFoundError):
    """Raised when the configured raw data directory is missing."""


class Settings(BaseSettings):
    """Locations of the data layers.

    ``ENGINE_DATA_DIR`` overrides the default ``<project>/data`` folder, which contains
    ``raw/`` (immutable downloads), ``silver/`` (canonical tables) and ``manifests/``.
    """

    model_config = SettingsConfigDict(env_prefix="ENGINE_")

    data_dir: Path = _PROJECT_ROOT / "data"

    @cached_property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"

    @cached_property
    def silver_dir(self) -> Path:
        return self.data_dir / "silver"

    @cached_property
    def manifest_dir(self) -> Path:
        return self.data_dir / "manifests"

    def require_raw_dir(self) -> Path:
        """Return the raw data directory or fail with an actionable message."""
        if not self.raw_dir.is_dir():
            raise DataDirError(
                f"Raw data directory not found: {self.raw_dir}. "
                "Set ENGINE_DATA_DIR to the folder that contains raw/ (see docs/DATA.md)."
            )
        return self.raw_dir
