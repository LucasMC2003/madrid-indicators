"""Hospital capacity: Catálogo Nacional de Hospitales 2025 + Comunidad de Madrid health registry.

* CNH 2025 (``CNH_2025.xlsx``, sheet ``DIRECTORIO DE HOSPITALES``, data at 31-12-2024): installed beds,
  class of centre and functional dependency for every hospital with more than 10 beds. Its key is the
  national ``CCN``; it shares no code with Nomecalles.
* Regional registry (``centros_servicios_establecimientos_sanitarios_*.csv``): one row per centre and
  service, keyed by the same ``CH…`` code as Nomecalles. Only the number of services is used; the entity
  ``NIF`` column is dropped.
* The Nomecalles → CNH link is a reviewed reference table (``reference/hospital_cnh_crosswalk.csv``)
  proposed by :func:`propose_cnh_crosswalk` (exact address first, then strong names) and checked by hand.
"""

import re
import unicodedata
from pathlib import Path
from typing import Any

import pandas as pd

CNH_SHEET = "DIRECTORIO DE HOSPITALES"
MADRID_PROVINCE = "28"
MIN_NAME_SCORE = 0.6
MIN_STREET_OVERLAP = 0.6

# CNH "Cód. Dep. Funcional" → ownership used by the indicator (f_t)
OWNERSHIP_BY_DEPENDENCY = {"2": "public", "7": "public", "20": "private", "21": "mutual"}

_NAME_STOPWORDS = {
    "hospital", "universitario", "clinica", "de", "del", "la", "el", "los", "las", "y", "madrid",
    "centro", "sanitario", "h", "u", "s", "l", "a", "sl", "sa",
}  # fmt: skip
_ADDRESS_STOPWORDS = {
    "calle", "avenida", "paseo", "plaza", "carretera", "ctra", "glorieta", "camino", "de", "del", "la",
    "el", "los", "las", "s", "n", "sn", "km", "k", "cl", "av",
}  # fmt: skip


def read_cnh(path: Path) -> pd.DataFrame:
    """Madrid hospitals of the CNH: ccn, cnh_name, address, cmun, beds, ownership, hospital_class."""
    raw = pd.read_excel(path, sheet_name=CNH_SHEET, dtype=str)
    madrid = raw[raw["Cód. Provincia"] == MADRID_PROVINCE]
    dependency = madrid["Cód. Dep. Funcional"].str.strip()
    unknown = sorted(set(dependency) - set(OWNERSHIP_BY_DEPENDENCY))
    if unknown:
        raise ValueError(f"{Path(path).name}: unmapped functional dependency codes {unknown}")
    return pd.DataFrame(
        {
            "ccn": madrid["CCN"].str.strip(),
            "cnh_name": madrid["Nombre Centro"].str.strip(),
            "address": madrid["Dirección"].str.strip(),
            # 6-digit INE code with check digit (280587) -> 5-digit cmun (28058)
            "cmun": madrid["Cód. Municipio"].str.strip().str[:5],
            "beds": pd.to_numeric(madrid["CAMAS"]).astype(int),
            "ownership": dependency.map(OWNERSHIP_BY_DEPENDENCY),
            "hospital_class": madrid["Clase de Centro"].str.strip(),
        }
    ).reset_index(drop=True)


def read_registry(path: Path) -> pd.DataFrame:
    """Hospitals (``CH…``) of the regional registry: registry_code, n_services."""
    raw = pd.read_csv(
        path, sep=";", encoding="utf-8-sig", dtype=str, usecols=["centro_nro_registro", "oferta_asistecial"]
    )
    hospitals = raw[raw["centro_nro_registro"].str.startswith("CH", na=False)]
    services = hospitals.groupby("centro_nro_registro")["oferta_asistecial"].nunique()
    return services.rename("n_services").rename_axis("registry_code").reset_index()


def propose_cnh_crosswalk(hospitals: pd.DataFrame, cnh: pd.DataFrame) -> pd.DataFrame:
    """Propose a CCN for each hospital point (columns facility_id, name, cmun, address).

    Same street and number in the same municipality wins (``method = address``); otherwise a name
    token overlap of at least 0.6 is accepted but flagged for review (``method = name``); anything
    weaker is left empty (``method = none``). The result is meant to be reviewed and saved as
    ``reference/hospital_cnh_crosswalk.csv``; the pipeline never matches names at run time.
    """
    rows = []
    for hospital in hospitals.itertuples():
        candidates = cnh[cnh["cmun"] == hospital.cmun]
        rows.append(_best_candidate(hospital, candidates))
    return pd.DataFrame(rows, columns=["facility_id", "ccn", "method", "name_score", "note"])


def hospital_attributes(
    crosswalk: pd.DataFrame, cnh: pd.DataFrame, registry: pd.DataFrame
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """capacity, ownership, subtype, n_services and cnh_ccn per hospital facility_id."""
    linked = crosswalk.dropna(subset=["ccn"])
    report = {
        "crosswalk_without_ccn": sorted(crosswalk.loc[crosswalk["ccn"].isna(), "facility_id"]),
        "crosswalk_ccn_not_in_cnh": sorted(set(linked["ccn"]) - set(cnh["ccn"])),
        "cnh_without_facility": sorted(set(cnh["ccn"]) - set(linked["ccn"])),
    }
    joined = linked.merge(cnh, on="ccn", how="inner")
    joined["registry_code"] = joined["facility_id"].str.removeprefix("hospital:")
    joined = joined.merge(registry, on="registry_code", how="left")
    attributes = pd.DataFrame(
        {
            "facility_id": joined["facility_id"],
            "capacity": joined["beds"].astype(float),
            "ownership": joined["ownership"],
            "subtype": joined["hospital_class"],
            "n_services": joined["n_services"].astype("Int64"),
            "cnh_ccn": joined["ccn"],
        }
    )
    return attributes, report


def _best_candidate(hospital: Any, candidates: pd.DataFrame) -> dict[str, Any]:
    best: tuple[tuple[bool, float], Any] | None = None
    for candidate in candidates.itertuples():
        score = _jaccard(
            _tokens(hospital.name, _NAME_STOPWORDS), _tokens(candidate.cnh_name, _NAME_STOPWORDS)
        )
        key = (_same_address(hospital.address, candidate.address), score)
        if best is None or key > best[0]:
            best = (key, candidate)
    if best is None:
        return {
            "facility_id": hospital.facility_id,
            "ccn": None,
            "method": "none",
            "name_score": 0.0,
            "note": "no CNH hospital in the municipality",
        }
    (same_address, score), candidate = best
    if same_address:
        method, note = "address", f"same address as CNH '{candidate.cnh_name}'"
    elif score >= MIN_NAME_SCORE:
        method, note = "name", f"REVIEW: name match '{candidate.cnh_name}', address differs"
    else:
        return {
            "facility_id": hospital.facility_id,
            "ccn": None,
            "method": "none",
            "name_score": round(score, 2),
            "note": f"best candidate '{candidate.cnh_name}' rejected",
        }
    return {
        "facility_id": hospital.facility_id,
        "ccn": candidate.ccn,
        "method": method,
        "name_score": round(score, 2),
        "note": note,
    }


def _normalize(text: object) -> str:
    return unicodedata.normalize("NFKD", str(text).lower()).encode("ascii", "ignore").decode()


def _tokens(text: object, stopwords: set[str]) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", _normalize(text)) if t not in stopwords}


def _jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a | b else 0.0


def _same_address(a: object, b: object) -> bool:
    street_a = {t for t in _tokens(a, _ADDRESS_STOPWORDS) if not t.isdigit()}
    street_b = {t for t in _tokens(b, _ADDRESS_STOPWORDS) if not t.isdigit()}
    if not street_a or not street_b:
        return False
    overlap = len(street_a & street_b) / min(len(street_a), len(street_b))
    number_a, number_b = re.findall(r"\d+", _normalize(a)), re.findall(r"\d+", _normalize(b))
    return overlap >= MIN_STREET_OVERLAP and number_a[:1] == number_b[:1]
