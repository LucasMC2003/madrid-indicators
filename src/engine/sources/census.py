"""INE population sources.

* ``Censo_2021.csv`` — Censos de Población y Viviendas 2021 by census section. UTF-8, ``;``, metadata
  lines, then a 3-level hierarchy: municipality rows (``28035 Carabaña;Total;Total;2169;``), district
  rows (``;Distrito 2803501;Total;2166;``) and section rows (``;;Sección 2803501001;2166;``).
  INE perturbs published counts for statistical confidentiality, so a municipal total and the sum
  of its sections differ by a multiple of 3 in either direction (``section_gap``, -18..+36).
* ``poblacion.csv`` — padrón by municipality, sex and year (``28035 Carabaña;Total;2024;2.352``),
  ``.`` as thousands separator, a province row (``28 Madrid``) and blank values (1997).
"""

import re
from pathlib import Path

import pandas as pd

CENSUS_YEAR = 2021
_CENSUS_HEADER = "Municipio de residencia;"
_CENSUS_GRAND_TOTAL = "Total;Total;Total;"
_MUNICIPALITY_ROW = re.compile(r"^(28\d{3}) .+;Total;Total;(\d+);?$")
_DISTRICT_ROW = re.compile(r"^;Distrito 28\d{5};Total;\d+;?$")
_SECTION_ROW = re.compile(r"^;;Secci\S+ (28\d{8});(\d+);?$")
_PADRON_ROW = re.compile(r"^(28\d{3}) [^;]+;Total;(\d{4});([\d.]+)$")
_PADRON_SKIPPED = re.compile(r'^(28 Madrid;|28\d{3} [^;]+;(Hombres|Mujeres);|28\d{3} [^;]+;Total;\d{4};""$)')


class CensusFormatError(ValueError):
    """A population file contains a row the parser does not understand."""


def read_section_population(censo_path: Path) -> pd.DataFrame:
    """``section_population``: section_id, cmun, population, year (Censo 2021)."""
    _, sections = _parse_censo(Path(censo_path))
    return sections


def read_municipal_population(censo_path: Path, padron_path: Path) -> pd.DataFrame:
    """``municipal_population``: Censo 2021 totals (with the gap to their sections) plus padrón years."""
    municipalities, sections = _parse_censo(Path(censo_path))
    section_total = sections.groupby("cmun")["population"].sum()
    censo = municipalities.assign(
        year=CENSUS_YEAR,
        source="censo",
        section_total=municipalities["cmun"].map(section_total).fillna(0).astype("Int64"),
    )
    censo["section_gap"] = (censo["population"] - censo["section_total"]).astype("Int64")

    padron = _parse_padron(Path(padron_path)).assign(source="padron", section_total=pd.NA, section_gap=pd.NA)
    columns = ["cmun", "year", "source", "population", "section_total", "section_gap"]
    combined = pd.concat([censo[columns], padron[columns]], ignore_index=True)
    return combined.astype({"section_total": "Int64", "section_gap": "Int64"})


def _parse_censo(path: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    lines = path.read_text(encoding="utf-8").splitlines()
    try:
        start = next(i for i, line in enumerate(lines) if line.startswith(_CENSUS_HEADER)) + 1
    except StopIteration:
        raise CensusFormatError(f"{path.name}: header '{_CENSUS_HEADER}' not found") from None

    municipalities, sections = [], []
    for number, line in enumerate(lines[start:], start=start + 1):
        if not line or line.startswith(_CENSUS_GRAND_TOTAL) or _DISTRICT_ROW.match(line):
            continue
        if match := _MUNICIPALITY_ROW.match(line):
            municipalities.append({"cmun": match.group(1), "population": int(match.group(2))})
        elif match := _SECTION_ROW.match(line):
            section_id = match.group(1)
            sections.append(
                {"section_id": section_id, "cmun": section_id[:5], "population": int(match.group(2))}
            )
        else:
            raise CensusFormatError(f"{path.name}:{number}: unrecognized row {line!r}")

    section_frame = pd.DataFrame(sections, columns=["section_id", "cmun", "population"]).assign(
        year=CENSUS_YEAR
    )
    return pd.DataFrame(municipalities, columns=["cmun", "population"]), section_frame


def _parse_padron(path: Path) -> pd.DataFrame:
    rows = []
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    for number, line in enumerate(lines[1:], start=2):
        if not line or _PADRON_SKIPPED.match(line):
            continue
        match = _PADRON_ROW.match(line)
        if not match:
            raise CensusFormatError(f"{path.name}:{number}: unrecognized row {line!r}")
        rows.append(
            {
                "cmun": match.group(1),
                "year": int(match.group(2)),
                "population": int(match.group(3).replace(".", "")),
            }
        )
    return pd.DataFrame(rows, columns=["cmun", "year", "population"])
