"""Catastro alphanumeric (CAT) adapter, from ``catastro_fin_cat_2006.pdf`` (ADR-0004).

Files are ISO-8859-1, fixed width (999 characters per record), one urban (``U``) and one
rustic (``R``) file per municipality. File names carry the **Catastro (DGC)** municipality
code, ``<28><DGC3><U|R>_<date>.CAT``, which differs from the INE code for six municipalities
(e.g. Madrid: DGC 900, INE 079; 020 and 021 are swapped). Records hold both codes, so the INE
code ``cmun`` is always taken from the records. Only record types 11 (parcel) and 15 (property)
are read. Positions below are 1-based as in the spec.
"""

import re
from pathlib import Path

import pandas as pd

RECORD_LENGTH = 999
ENCODING = "iso-8859-1"
RESIDENTIAL_USE = "V"
MADRID_DELEGATION = "28"
_FILE_NAME = re.compile(r"^(28\d{3})([UR])_")

# name: (start, length) — 1-based start, as printed in the spec
PARCEL_FIELDS = {
    "delegation": (24, 2),
    "dgc_municipality": (26, 3),
    "refcat": (31, 14),
    "ine_municipality": (81, 3),
    "land_area_m2": (296, 10),
    "built_area_m2": (306, 7),
    "x": (334, 9),
    "y": (343, 10),
}
MIN_YEAR, MAX_YEAR = 1000, 2100  # plausible construction years (cadastral_units contract)
UNIT_FIELDS = {
    "delegation": (24, 2),
    "dgc_municipality": (26, 3),
    "unit_class": (29, 2),
    "refcat": (31, 14),
    "unit_seq": (45, 4),
    "ine_municipality": (123, 3),
    "year_built": (372, 4),
    "use_code": (428, 1),
    "built_area_m2": (442, 10),
}


class CatFormatError(ValueError):
    """The CAT file does not follow the expected format."""


def parse_cat(path: Path, cmun: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Parse one CAT file into ``cadastral_parcels`` and ``cadastral_units`` frames."""
    path = Path(path)
    dgc, source = _parse_name(path)
    records = _read_records(path)

    parcels = _extract(records.get("11", []), PARCEL_FIELDS)
    units = _extract(records.get("15", []), UNIT_FIELDS)
    _check_municipality(pd.concat([parcels, units]), dgc, cmun, path)

    return _tidy_parcels(parcels, cmun, source), _tidy_units(units, cmun, source)


def derive_parcel_attributes(parcels: pd.DataFrame, units: pd.DataFrame) -> pd.DataFrame:
    """Dwellings, residential area and dominant use (largest built area) per parcel."""
    is_residential = units["use_code"] == RESIDENTIAL_USE
    dwellings = units[is_residential].groupby("refcat").size()
    residential_area = units[is_residential].groupby("refcat")["built_area_m2"].sum()
    area_by_use = units.dropna(subset=["use_code"]).groupby(["refcat", "use_code"])["built_area_m2"].sum()
    dominant = (
        area_by_use.rename("area")
        .reset_index()
        .sort_values(["refcat", "area", "use_code"], ascending=[True, False, True], kind="stable")
        .drop_duplicates("refcat")
    )

    base = parcels.drop_duplicates("refcat")[["refcat", "cmun"]].set_index("refcat")
    return base.assign(
        dwellings=dwellings.reindex(base.index, fill_value=0).astype(int),
        residential_area_m2=residential_area.reindex(base.index, fill_value=0.0).astype(float),
        dominant_use=dominant.set_index("refcat")["use_code"].reindex(base.index),
    ).reset_index()


def municipality_codes(cat_dir: Path) -> pd.DataFrame:
    """Index the CAT files of a folder: DGC code (file name), INE code (records), path, source.

    Only the first parcel record of each file is read, so indexing the region takes seconds.
    """
    rows = []
    for path in sorted(Path(cat_dir).glob("*.CAT")):
        dgc, source = _parse_name(path)
        rows.append({"dgc": dgc, "ine": _first_parcel_ine(path), "path": path, "source": source})
    return pd.DataFrame(rows, columns=["dgc", "ine", "path", "source"])


def _first_parcel_ine(path: Path) -> str:
    start, length = PARCEL_FIELDS["ine_municipality"]
    with path.open("rb") as handle:
        for raw in handle:
            if raw.startswith(b"11"):
                return MADRID_DELEGATION + raw.decode(ENCODING)[start - 1 : start - 1 + length]
    raise CatFormatError(f"{path.name}: no parcel records (11)")


def _parse_name(path: Path) -> tuple[str, str]:
    match = _FILE_NAME.match(path.name)
    if not match:
        raise CatFormatError(f"{path.name}: expected '28<DGC3><U|R>_<date>.CAT'")
    return match.group(1), match.group(2)


_KEPT_RECORDS = (b"01", b"11", b"15")


def _read_records(path: Path) -> dict[str, list[str]]:
    """Stream the file and keep only header, parcel and property records (Madrid is 6.6 GB)."""
    records: dict[str, list[str]] = {}
    with path.open("rb") as handle:
        for number, raw in enumerate(handle, start=1):
            line = raw.rstrip(b"\r\n")
            if not line:
                continue
            if len(line) != RECORD_LENGTH:
                raise CatFormatError(
                    f"{path.name}:{number}: record length {len(line)}, expected {RECORD_LENGTH}"
                )
            if line[:2] in _KEPT_RECORDS:
                records.setdefault(line[:2].decode(), []).append(line.decode(ENCODING))
    if "01" not in records:
        raise CatFormatError(f"{path.name}: header record 01 missing")
    return records


def _extract(lines: list[str], fields: dict[str, tuple[int, int]]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            name: [line[start - 1 : start - 1 + length].strip() for line in lines]
            for name, (start, length) in fields.items()
        }
    )


def _check_municipality(records: pd.DataFrame, dgc: str, cmun: str, path: Path) -> None:
    delegations = set(records["delegation"]) - {MADRID_DELEGATION}
    if delegations:
        raise CatFormatError(f"{path.name}: delegation {sorted(delegations)}, expected {MADRID_DELEGATION}")
    other_dgc = set(MADRID_DELEGATION + records["dgc_municipality"]) - {dgc}
    if other_dgc:
        raise CatFormatError(f"{path.name}: records with DGC {sorted(other_dgc)}, file name says {dgc}")
    found = set(MADRID_DELEGATION + records["ine_municipality"]) - {cmun}
    if found:
        raise CatFormatError(f"{path.name}: records for {sorted(found)}, requested {cmun}")


def _number(column: pd.Series, decimals: int = 0) -> pd.Series:
    values = pd.to_numeric(column.replace("", None), errors="raise").astype(float)
    return values / 10**decimals


def _tidy_parcels(raw: pd.DataFrame, cmun: str, source: str) -> pd.DataFrame:
    x, y = _number(raw["x"], 2), _number(raw["y"], 2)
    has_coordinates = (x > 0) & (y > 0)
    return pd.DataFrame(
        {
            "refcat": raw["refcat"],
            "cmun": cmun,
            "source": source,
            "land_area_m2": _number(raw["land_area_m2"]).fillna(0.0),
            "built_area_m2": _number(raw["built_area_m2"]).fillna(0.0),
            "x": x.where(has_coordinates),
            "y": y.where(has_coordinates),
        }
    )


def _tidy_units(raw: pd.DataFrame, cmun: str, source: str) -> pd.DataFrame:
    year = pd.to_numeric(raw["year_built"].replace("", None)).astype("Int64")
    return pd.DataFrame(
        {
            "refcat": raw["refcat"],
            "cmun": cmun,
            "source": source,
            "unit_seq": pd.to_numeric(raw["unit_seq"]).astype(int),
            "unit_class": raw["unit_class"],
            "use_code": raw["use_code"].replace("", None),
            "built_area_m2": _number(raw["built_area_m2"]).fillna(0.0),
            # 0 = unknown; out-of-range values are source typos (Alcobendas has a year 0187, DATA.md)
            "year_built": year.where(year.between(MIN_YEAR, MAX_YEAR)),
        }
    )
