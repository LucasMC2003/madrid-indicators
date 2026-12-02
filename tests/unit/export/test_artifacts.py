"""Writing an immutable public data version (docs/DATA_PRODUCT.md, plan T1b)."""

import hashlib
import json
import shutil

import pandas as pd
import pytest

from engine.export.artifacts import Marts, write_version
from engine.export.contracts import FactSheet, Manifest, SearchIndex
from engine.export.disclosure import suppress_cells
from engine.export.marts import facilities_mart, municipalities_mart, sections_mart, zbs_mart

CREATED = "2026-12-02T00:00:00+00:00"


@pytest.fixture
def marts(geography):
    municipalities, sections, zbs, nodes, census, hospitals = geography
    population = pd.DataFrame(
        {
            "cmun": ["28001", "28002"],
            "year": [2021, 2021],
            "source": ["censo", "censo"],
            "population": [52, 51],
        }
    )
    grid_nodes = pd.DataFrame(
        {
            "cell_id": ["E0N0", "E250N0", "E500N0", "E2500N250"],
            "section_id": ["2800101001", "2800101001", "2800101001", "2800201001"],
            "cmun": ["28001", "28001", "28001", "28002"],
            "population": [30, 10, 12, 50],
            "dwellings": [10, 4, 1, 20],
        }
    )
    return Marts(
        sections=sections_mart(sections, municipalities, census, nodes, zbs, hospitals),
        zbs=zbs_mart(zbs, nodes),
        municipalities=municipalities_mart(municipalities, population, nodes, sections, hospitals, {}, 3600),
        grid=suppress_cells(grid_nodes),
        facilities=facilities_mart(hospitals),
        scope="partial",
        runs={"dasymetric_landuse": "0123456789ab"},
    )


def _write(marts, tmp_path, version="test", tiles=False):
    return write_version(marts, tmp_path / "public", version, created=CREATED, tiles=tiles)


def test_version_folder_has_manifest_with_checksums_of_every_file(marts, tmp_path):
    folder = _write(marts, tmp_path)
    manifest = Manifest.model_validate_json((folder / "manifest.json").read_text())
    listed = {f.path for f in manifest.files}
    on_disk = {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()} - {"manifest.json"}
    assert listed == on_disk
    for entry in manifest.files:
        data = (folder / entry.path).read_bytes()
        assert entry.sha256 == hashlib.sha256(data).hexdigest()
        assert entry.bytes == len(data)
    assert manifest.version == "test"
    assert manifest.scope == "partial"
    assert set(manifest.class_breaks) == {"e2sfca", "two_sfca"}
    # three sections with values: fewer distinct values than 5 classes -> one class per value
    assert len(manifest.class_breaks["e2sfca"].upper) == 3


def test_versions_are_immutable(marts, tmp_path):
    _write(marts, tmp_path)
    with pytest.raises(FileExistsError):
        _write(marts, tmp_path)


@pytest.mark.parametrize("version", ["Bad Version", "../escape", "", "UPPER"])
def test_version_label_is_validated(marts, tmp_path, version):
    with pytest.raises(ValueError, match="version"):
        _write(marts, tmp_path, version=version)


def test_output_is_byte_deterministic(marts, tmp_path):
    first = _write(marts, tmp_path / "a")
    second = _write(marts, tmp_path / "b")
    files = sorted(p.relative_to(first) for p in first.rglob("*") if p.is_file())
    assert files == sorted(p.relative_to(second) for p in second.rglob("*") if p.is_file())
    for path in files:
        assert (first / path).read_bytes() == (second / path).read_bytes(), path


def test_fact_sheets_and_search_index_follow_their_contracts(marts, tmp_path):
    folder = _write(marts, tmp_path)
    sheet = FactSheet.model_validate_json((folder / "sheets/municipalities/28001.json").read_text())
    assert sheet.name == "Uno"
    assert [s.section_id for s in sheet.sections] == ["2800101001", "2800101002"]
    assert sheet.sections[0].label == "Distrito 01, sección 001"
    assert sheet.neighbours[0].cmun == "28002"
    assert sheet.nearest_hospitals[0].facility_id == "h1"
    assert sheet.n_ranked == 2
    index = SearchIndex.model_validate_json((folder / "index/search.json").read_text())
    kinds = {e.kind for e in index.entries}
    assert kinds == {"municipio", "seccion", "zbs", "hospital"}
    bbox = next(e.bbox for e in index.entries if e.id == "28001")
    assert bbox[0] < bbox[2] and bbox[1] < bbox[3]  # WGS84 lon/lat
    for name in ("manifest", "fact-sheet", "search-index"):
        assert json.loads((folder / f"schemas/{name}.schema.json").read_text())["title"]


def test_search_index_lists_every_hospital_so_keyboard_users_can_select_it(marts, tmp_path):
    folder = _write(marts, tmp_path)
    index = SearchIndex.model_validate_json((folder / "index/search.json").read_text())
    hospitals = [e for e in index.entries if e.kind == "hospital"]
    assert [e.id for e in hospitals] == ["h1", "h2", "h3"]  # beds unknown included: they are on the map too
    first = hospitals[0]
    assert first.label == "H Uno · 28001"
    assert first.cmun == "28001"
    assert first.bbox[0] == first.bbox[2] and first.bbox[1] == first.bbox[3]  # a point


def test_grid_table_never_contains_suppressed_cells_or_exact_counts(marts, tmp_path):
    folder = _write(marts, tmp_path)
    grid = pd.read_csv(folder / "tables/grid_250m.csv", dtype=str)
    assert list(grid.columns) == ["cell_id", "cmun", "population_est", "band"]
    suppressed = set(marts.grid.loc[marts.grid["suppressed"], "cell_id"])
    assert suppressed and not suppressed & set(grid["cell_id"])
    assert (grid["population_est"].astype(int) % 5 == 0).all()


def test_tables_have_no_model_intermediates(marts, tmp_path):
    folder = _write(marts, tmp_path)
    for path in (folder / "tables").glob("*.csv"):
        header = path.read_text().splitlines()[0]
        assert "node_id" not in header and "geometry" not in header, path


@pytest.mark.skipif(shutil.which("tippecanoe") is None, reason="tippecanoe not installed")
def test_tiles_are_a_pmtiles_archive_with_all_layers(marts, tmp_path):
    folder = _write(marts, tmp_path, tiles=True)
    data = (folder / "tiles/indicators.pmtiles").read_bytes()
    assert data[:7] == b"PMTiles"
    manifest = Manifest.model_validate_json((folder / "manifest.json").read_text())
    assert set(manifest.layers) == {"sections", "zbs", "municipalities", "grid_250m", "facilities"}
