"""JSON Schemas of the published artifacts must compile to precise TypeScript types (plan T3)."""

from engine.export.contracts import FactSheet, SearchEntry


def test_bbox_schema_is_four_numbers_without_prefix_items():
    for model in (FactSheet, SearchEntry):
        schema = model.model_json_schema()
        bbox = schema["properties"]["bbox"]
        assert bbox["type"] == "array" and bbox["items"] == {"type": "number"}
        assert bbox["minItems"] == bbox["maxItems"] == 4
        assert "prefixItems" not in bbox
