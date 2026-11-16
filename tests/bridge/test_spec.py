"""Schema and semantic validation tests."""
from __future__ import annotations

import copy
from pathlib import Path

from labview_ai.bridge.registry import REGISTRY_REVISION, node_keys
from labview_ai.bridge.spec import registry_snapshot, target_support, validate_spec


def _codes(validation) -> str:
    return " | ".join(validation.diagnostics)


def test_canonical_add_spec_is_valid_and_detached(add_spec) -> None:
    validation = validate_spec(add_spec)
    assert validation.ok, validation.diagnostics
    assert validation.spec is not None
    assert validation.spec is not add_spec
    assert validation.target == "host"
    assert validation.vi_name == "Add_Two_Numbers"
    assert validation.node_keys == ("numeric.add",)
    assert validation.unverified_native_nodes == ("add1",)
    assert validation.sha256 and len(validation.sha256) == 64

    add_spec["vi"]["description"] = "mutated after validation"
    assert validation.spec["vi"]["description"] == "Sum two DBL inputs."


def test_hash_is_stable_for_equivalent_specs(add_spec) -> None:
    reordered = dict(reversed(list(add_spec.items())))
    first = validate_spec(add_spec)
    second = validate_spec(copy.deepcopy(reordered))
    assert first.ok and second.ok
    assert first.sha256 == second.sha256


def test_unknown_node_key_is_rejected(add_spec) -> None:
    add_spec["nodes"][0]["key"] = "invented.function"
    validation = validate_spec(add_spec)
    assert not validation.ok
    assert "UNKNOWN_NODE" in _codes(validation)
    assert "trusted registry" in _codes(validation)


def test_duplicate_ids_are_rejected(add_spec) -> None:
    add_spec["indicators"][0]["id"] = "a"
    validation = validate_spec(add_spec)
    assert not validation.ok
    assert "DUPLICATE_ID" in _codes(validation)


def test_duplicate_labels_are_rejected(add_spec) -> None:
    add_spec["indicators"][0]["name"] = "A"
    validation = validate_spec(add_spec)
    assert not validation.ok
    assert "DUPLICATE_LABEL" in _codes(validation)


def test_missing_required_input_is_rejected(add_spec) -> None:
    add_spec["connections"] = [c for c in add_spec["connections"] if c["to"] != "add1.x"]
    validation = validate_spec(add_spec)
    assert not validation.ok
    assert "UNCONNECTED_PORT" in _codes(validation)
    assert "add1.x" in _codes(validation)


def test_unconnected_indicator_is_rejected(add_spec) -> None:
    add_spec["connections"] = [c for c in add_spec["connections"] if c["to"] != "sum.value"]
    validation = validate_spec(add_spec)
    assert not validation.ok
    assert "indicator 'sum' is not driven" in _codes(validation)


def test_type_mismatch_is_rejected(add_spec) -> None:
    add_spec["indicators"][0]["data_type"] = "Boolean"
    validation = validate_spec(add_spec)
    assert not validation.ok
    assert "TYPE_MISMATCH" in _codes(validation)


def test_multiple_drivers_are_rejected(add_spec) -> None:
    add_spec["connections"].append({"from": "b.value", "to": "add1.x"})
    validation = validate_spec(add_spec)
    assert not validation.ok
    assert "MULTIPLE_DRIVERS" in _codes(validation)


def test_wrong_direction_is_rejected(add_spec) -> None:
    add_spec["connections"].append({"from": "sum.value", "to": "add1.x"})
    validation = validate_spec(add_spec)
    assert not validation.ok
    assert "WRONG_DIRECTION" in _codes(validation)


def test_cycle_is_rejected(add_spec) -> None:
    add_spec["nodes"] = [
        {"id": "add1", "key": "numeric.add"},
        {"id": "add2", "key": "numeric.add"},
    ]
    add_spec["connections"] = [
        {"from": "a.value", "to": "add1.x"},
        {"from": "b.value", "to": "add1.y"},
        {"from": "add1.result", "to": "add2.x"},
        {"from": "add2.result", "to": "add1.y"},
        {"from": "add2.result", "to": "sum.value"},
    ]
    validation = validate_spec(add_spec)
    assert not validation.ok
    assert "CYCLE_DETECTED" in _codes(validation)


def test_unknown_endpoint_is_rejected(add_spec) -> None:
    add_spec["connections"][0]["from"] = "ghost.value"
    validation = validate_spec(add_spec)
    assert not validation.ok
    assert "UNKNOWN_ENDPOINT" in _codes(validation)


def test_unknown_port_is_rejected(add_spec) -> None:
    add_spec["connections"][0]["to"] = "add1.zzz"
    validation = validate_spec(add_spec)
    assert not validation.ok
    assert "UNKNOWN_PORT" in _codes(validation)


def test_node_parameters_are_not_silently_ignored(add_spec) -> None:
    add_spec["nodes"][0]["parameters"] = {"rounding": "nearest"}
    validation = validate_spec(add_spec)
    assert not validation.ok
    assert "UNSUPPORTED_NODE_PARAMETERS" in _codes(validation)


def test_schema_rejects_extra_command_field(add_spec) -> None:
    add_spec["exec"] = "rm -rf /"
    validation = validate_spec(add_spec)
    assert not validation.ok
    assert "SCHEMA" in _codes(validation)


def test_schema_rejects_path_like_vi_name(add_spec) -> None:
    add_spec["vi"]["name"] = "../../Evil"
    validation = validate_spec(add_spec)
    assert not validation.ok
    assert "SCHEMA" in _codes(validation)


def test_schema_rejects_non_build_only_behavior(add_spec) -> None:
    add_spec["behavior"] = "execute"
    validation = validate_spec(add_spec)
    assert not validation.ok
    assert "SCHEMA" in _codes(validation)


def test_schema_rejects_unknown_target(add_spec) -> None:
    add_spec["vi"]["target"] = "esp32"
    validation = validate_spec(add_spec)
    assert not validation.ok
    assert "SCHEMA" in _codes(validation)


def test_missing_schema_fails_closed(add_spec, tmp_path: Path) -> None:
    validation = validate_spec(add_spec, schema_path=tmp_path / "missing.json")
    assert not validation.ok
    assert "SCHEMA_UNAVAILABLE" in _codes(validation)


def test_oversized_spec_is_rejected(add_spec) -> None:
    add_spec["vi"]["description"] = "x" * 300_000
    # The schema also limits description length; either way it must fail.
    validation = validate_spec(add_spec)
    assert not validation.ok


def test_target_support_is_explicit() -> None:
    ok, reason = target_support("host")
    assert ok and reason == ""
    ok, reason = target_support("myrio_rt")
    assert not ok and "TARGET_NOT_SUPPORTED" in reason
    ok, reason = target_support("esp32")
    assert not ok and "TARGET_INVALID" in reason


def test_registry_is_honest_about_native_verification() -> None:
    snapshot = registry_snapshot()
    assert snapshot["revision"] == REGISTRY_REVISION
    assert "numeric.add" in node_keys()
    assert all(node["native_verified"] is False for node in snapshot["nodes"].values())
    assert all(node["status"] == "candidate-unverified" for node in snapshot["nodes"].values())
    for node in snapshot["nodes"].values():
        assert "native_class_name" not in node
