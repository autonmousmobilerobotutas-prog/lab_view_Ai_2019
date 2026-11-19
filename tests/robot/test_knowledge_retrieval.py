"""Approved local claims remain source-scoped, conditional, and offline."""
from __future__ import annotations

import copy

import pytest

import labview_ai.robot as robot


def _api(name: str):
    return getattr(robot, name)


def test_packaged_claim_registry_loads_and_covers_core_kit() -> None:
    knowledge = _api("load_knowledge")()

    assert knowledge["schema_version"] == "robot-knowledge-claims/v1"
    covered = {component for claim in knowledge["claims"] for component in claim["components"]}
    assert {
        "drive_motors",
        "motor_mount",
        "gusset_90",
        "frame",
        "omni_wheels",
        "myrio",
        "md2",
        "power_12v",
        "ultrasonic",
        "infrared",
        "webcam",
        "upright_frame",
        "gripper",
    } <= covered


def test_exact_part_number_retrieves_conditional_source_scoped_claim() -> None:
    claims = _api("retrieve_claims")("62534")

    assert claims
    assert claims[0]["id"] == "MOUNT-62534-IDENTITY"
    assert claims[0]["sources"] == ["CAD-MOUNT-62534"]
    assert "actual" in claims[0]["condition"].casefold()


def test_informal_alias_retrieves_motor_mount_application() -> None:
    claims = _api("retrieve_claims")("Where does the motor brace belong?")

    assert any(claim["id"] == "MOUNT-62534-APPLICATION" for claim in claims)
    assert all(claim["evidence_level"] != "hardware_verified" for claim in claims)


def test_candidate_motor_specifications_require_exact_model_match() -> None:
    claims = _api("retrieve_claims")("62688 motor specifications")
    spec = next(claim for claim in claims if claim["id"] == "MOTOR-62688-SPEC")

    assert spec["facts"]["rated_voltage"] == {"value": 12, "unit": "V"}
    assert spec["facts"]["stall_current"] == {"value": 8.7, "unit": "A"}
    assert spec["evidence_level"] == "documented_reference"
    assert "exact" in spec["condition"].casefold()
    assert "candidate" in spec["condition"].casefold()


def test_every_claim_reference_is_validated_against_catalog() -> None:
    catalog = robot.load_catalog()
    knowledge = _api("load_knowledge")()

    assert _api("validate_knowledge")(knowledge, catalog) is knowledge
    known_sources = {source["id"] for source in catalog["sources"]}
    assert all(set(claim["sources"]) <= known_sources for claim in knowledge["claims"])


@pytest.mark.parametrize("query", ["", " ", "x" * 501])
def test_retrieval_query_is_bounded(query: str) -> None:
    with pytest.raises(ValueError, match="Query"):
        _api("retrieve_claims")(query)


@pytest.mark.parametrize("limit", [0, 51, True])
def test_retrieval_limit_is_bounded(limit) -> None:
    with pytest.raises(ValueError, match="Limit"):
        _api("retrieve_claims")("motor", limit=limit)


@pytest.mark.parametrize(
    "change",
    [
        lambda doc: doc["claims"][0].update(components=["missing_part"]),
        lambda doc: doc["claims"][0].update(sources=["MISSING-SOURCE"]),
        lambda doc: doc["claims"][0].update(evidence_level="hardware_verified"),
        lambda doc: doc["claims"][0].update(statement="Run the motor now"),
        lambda doc: doc["claims"][0].update(condition="Deploy to the robot now"),
        lambda doc: doc["claims"][0].update(applications=["Energize the motor"]),
        lambda doc: doc["claims"][0].update(compatibility=["Disable the stop"]),
        lambda doc: doc["claims"][0].update(risks=["Flash the FPGA"]),
        lambda doc: doc["claims"][0].update(next_steps=["Bypass the stop"]),
    ],
)
def test_dangling_or_unsafe_claims_are_rejected(change) -> None:
    knowledge = copy.deepcopy(_api("load_knowledge")())
    change(knowledge)

    with pytest.raises(robot.CatalogError):
        _api("validate_knowledge")(knowledge, robot.load_catalog())
