"""Evidence-aware inventory tests; no LabVIEW, ROS, model or network required."""
from __future__ import annotations

import copy
import json

import pytest

from labview_ai.robot import (
    CatalogError,
    component_gaps,
    find_components,
    load_catalog,
    status_summary,
    validate_catalog,
)


def test_default_inventory_loads_and_tracks_the_real_robot() -> None:
    data = load_catalog()
    assert data["schema_version"] == "robot-kit-inventory/v1"
    assert len(data["components"]) >= 15
    assert len(data["sources"]) >= 8
    assert len(data["subsystems"]) >= 7
    wheels = find_components(data, "omni")
    assert len(wheels) == 1
    assert wheels[0]["count"] == 4
    assert wheels[0]["test_status"] == "unverified"


def test_future_hardware_is_not_present_or_verified() -> None:
    data = load_catalog()
    pi = find_components(data, "raspberry pi")
    assert len(pi) == 1
    assert pi[0]["state"] == "proposed"
    assert pi[0]["count"] is None
    assert not any(c["test_status"] == "passed" for c in data["components"])
    summary = status_summary(data)
    assert summary["hardware_tests_claimed_passed"] == 0
    assert summary["component_records"] == len(data["components"])
    assert len(component_gaps(data)) == len(data["components"])


@pytest.mark.parametrize("change", [
    lambda doc: doc["components"][1].update(id=doc["components"][0]["id"]),
    lambda doc: doc["components"][0].update(evidence=["MISSING"]),
    lambda doc: doc["components"][0].update(test_status="passed"),
    lambda doc: doc["components"][0].update(state="hardware_certified"),
    lambda doc: doc["components"][0].update(count=-1),
    lambda doc: doc["sources"][1].update(id=doc["sources"][0]["id"]),
    lambda doc: doc["subsystems"][1].update(id=doc["subsystems"][0]["id"]),
])
def test_invalid_or_misleading_inventory_is_rejected(change) -> None:
    doc = copy.deepcopy(load_catalog())
    change(doc)
    with pytest.raises(CatalogError):
        validate_catalog(doc)


def test_loading_custom_untrusted_json_is_bounded_and_validated(tmp_path) -> None:
    path = tmp_path / "kit.json"
    path.write_text(json.dumps(load_catalog()), encoding="utf-8")
    assert load_catalog(path)["schema_version"] == "robot-kit-inventory/v1"
    path.write_bytes(b"{" + b"x" * (256 * 1024))
    with pytest.raises(CatalogError):
        load_catalog(path)


def test_search_validation() -> None:
    data = load_catalog()
    with pytest.raises(ValueError):
        find_components(data, "")
    with pytest.raises(ValueError):
        find_components(data, "motor", limit=0)
    assert find_components(data, "unobtainium") == []


def test_curated_part_numbers_and_aliases_resolve_to_kit_records() -> None:
    data = load_catalog()

    mount = find_components(data, "62534")
    assert [item["id"] for item in mount] == ["motor_mount"]
    assert mount[0]["part_numbers"] == [
        {"value": "62534", "status": "candidate_reference"}
    ]
    assert [item["id"] for item in find_components(data, "motor brace")] == ["motor_mount"]
    assert [item["id"] for item in find_components(data, "MXP-MD2")] == ["md2"]


def test_legacy_v1_catalog_without_identity_extensions_still_validates() -> None:
    data = copy.deepcopy(load_catalog())
    for component in data["components"]:
        component.pop("aliases", None)
        component.pop("part_numbers", None)

    assert validate_catalog(data)["schema_version"] == "robot-kit-inventory/v1"


def test_duplicate_aliases_across_components_are_rejected() -> None:
    data = copy.deepcopy(load_catalog())
    data["components"][0]["aliases"] = ["shared informal name"]
    data["components"][1]["aliases"] = ["Shared Informal Name"]

    with pytest.raises(CatalogError, match="Duplicate component alias"):
        validate_catalog(data)


@pytest.mark.parametrize("value", ["NI myRIO-1900", "myrio", "62534"])
def test_alias_cannot_shadow_other_component_identity(value) -> None:
    catalog = load_catalog()
    frame = next(item for item in catalog["components"] if item["id"] == "frame")
    frame["aliases"].append(value)
    with pytest.raises(CatalogError, match="identity|Duplicate component alias"):
        validate_catalog(catalog)


@pytest.mark.parametrize(
    "part_numbers",
    [
        [{"value": "62534", "status": "verified_on_robot"}],
        [{"value": "", "status": "candidate_reference"}],
        [{"value": "62534"}],
        "62534",
    ],
)
def test_malformed_or_overclaimed_part_numbers_are_rejected(part_numbers) -> None:
    data = copy.deepcopy(load_catalog())
    data["components"][0]["part_numbers"] = part_numbers

    with pytest.raises(CatalogError, match="part number"):
        validate_catalog(data)
