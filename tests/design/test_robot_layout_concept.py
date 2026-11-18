"""Conceptual design artifacts must not fake measured CAD or electrical signoff."""
from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[2]


def test_layout_schema_and_concept() -> None:
    schema = json.loads((ROOT / "schemas/robot-layout-concept.v1.schema.json").read_text())
    layout = json.loads((ROOT / "design/robot/layout_concept.v1.json").read_text())
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=None)
    assert list(validator.iter_errors(layout)) == []
    assert layout["status"] == "CONCEPT_NOT_MEASURED_OR_APPROVED"
    assert layout["geometry"]["usable_design_dimensions_mm"] is None
    assert layout["geometry"]["mass_properties"] is None
    assert all(x["measured_center_mm"] is None for x in layout["placement_concepts"])
    assert len(layout["constraints"]) >= 8


def test_layout_parts_exist_in_catalog_and_proposals_not_claimed_bought() -> None:
    layout = json.loads((ROOT / "design/robot/layout_concept.v1.json").read_text())
    catalog = json.loads((ROOT / "src/labview_ai/robot/kit_inventory.json").read_text())
    known_parts = {item["id"]: item for item in catalog["components"]}
    assert len({c["id"] for c in layout["placement_concepts"]}) == len(layout["placement_concepts"])
    for placement in layout["placement_concepts"]:
        assert placement["part_id"] in known_parts
        if placement["part_id"] in ("raspberry_pi_5", "lidar"):
            assert known_parts[placement["part_id"]]["state"] == "proposed"
            assert placement["qty"] is None
    assert "M1_AND_E1" in layout["release_gate"]


def test_driver_and_wheel_proposals_do_not_invent_verified_dimensions() -> None:
    layout = json.loads((ROOT / "design/robot/layout_concept.v1.json").read_text())
    assert len([x for x in layout["placement_concepts"] if x["part_id"] == "drive_motors"]) == 4
    assert all(x["measured_center_mm"] is None for x in layout["placement_concepts"])
    assert any(c["name"] == "four_channel_drive" for c in layout["constraints"])
    assert any(c["name"] == "MD2_analog_ownership" for c in layout["constraints"])
