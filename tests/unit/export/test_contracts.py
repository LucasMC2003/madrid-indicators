"""JSON Schemas of the published artifacts must compile to precise TypeScript types (plan T3)."""

import json
from pathlib import Path

from engine.export.contracts import SCHEMAS, FactSheet, SearchEntry

WEB = Path(__file__).resolve().parents[3] / "web"


def test_bbox_schema_is_four_numbers_without_prefix_items():
    for model in (FactSheet, SearchEntry):
        schema = model.model_json_schema()
        bbox = schema["properties"]["bbox"]
        assert bbox["type"] == "array" and bbox["items"] == {"type": "number"}
        assert bbox["minItems"] == bbox["maxItems"] == 4
        assert "prefixItems" not in bbox


def test_web_fixture_schemas_match_the_pydantic_contracts():
    """Web types come from the fixture schemas: a contract change must re-export the fixture (CI)."""
    version = json.loads((WEB / "data-version.json").read_text(encoding="utf-8"))["version"]
    folder = WEB / "fixtures" / "data" / version / "schemas"
    for name, model in SCHEMAS.items():
        committed = json.loads((folder / f"{name}.schema.json").read_text(encoding="utf-8"))
        assert committed == model.model_json_schema(), f"{name}: re-run engine export for the web fixture"
