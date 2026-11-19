"""Canonical resources must work from any working directory."""
import pytest
from jsonschema import Draft202012Validator


def test_resources_validate_example_and_layout_outside_checkout(tmp_path, monkeypatch):
    from labview_ai.resources import load_json

    monkeypatch.chdir(tmp_path)
    schema = load_json("vi-spec.v1.schema.json")
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(load_json("add-two-numbers.v1.json"))
    layout_schema = load_json("robot-layout-concept.v1.schema.json")
    Draft202012Validator(layout_schema).validate(load_json("layout_concept.v1.json"))


@pytest.mark.parametrize("name", ["../README.md", "C:/secret", "unknown.json", ""])
def test_resource_loader_rejects_arbitrary_paths(name):
    from labview_ai.resources import load_json

    with pytest.raises(ValueError):
        load_json(name)

def test_packaged_resources_match_canonical_sources():
    import json
    from pathlib import Path

    from labview_ai.resources import load_json
    root = Path(__file__).resolve().parents[1]
    for source in ('schemas/vi-spec.v1.schema.json', 'schemas/robot-layout-concept.v1.schema.json', 'examples/add-two-numbers.v1.json', 'design/robot/layout_concept.v1.json'):
        assert load_json(Path(source).name) == json.loads((root / source).read_text('utf-8'))
