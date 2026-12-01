"""CAT adapter on complete Carabaña files. Counts come from `cut -c1-2 | sort | uniq -c`."""

from pathlib import Path

import pytest

from engine.io import validate
from engine.schemas import get_spec
from engine.sources.cadastre_cat import derive_parcel_attributes, parse_cat

pytestmark = pytest.mark.data


@pytest.mark.parametrize(
    ("folder", "name", "n_parcels", "n_units"),
    [
        ("28_U_17012025_CAT_descomprimidos", "28035U_17012025.CAT", 1735, 2425),
        ("28_R_17012025_CAT_descomprimidos", "28035R_17012025.CAT", 6236, 6333),
    ],
)
def test_full_file_counts_and_contracts(
    raw_dir: Path, folder: str, name: str, n_parcels: int, n_units: int
) -> None:
    parcels, units = parse_cat(raw_dir / folder / name, cmun="28035")

    assert len(parcels) == n_parcels
    assert len(units) == n_units
    validate(parcels, get_spec("cadastral_parcels"), cmun="28035")
    validate(units, get_spec("cadastral_units"), cmun="28035")
    validate(derive_parcel_attributes(parcels, units), get_spec("parcel_attributes"), cmun="28035")
