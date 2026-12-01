"""Shared fixtures."""

from pathlib import Path

import pytest

from engine.config import Settings


@pytest.fixture(scope="session")
def raw_dir() -> Path:
    """The real raw data directory; tests using it are skipped when it is missing."""
    path = Settings().raw_dir
    if not path.is_dir():
        pytest.skip(f"raw data not available at {path}")
    return path
