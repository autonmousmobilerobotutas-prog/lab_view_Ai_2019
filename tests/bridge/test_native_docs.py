"""Static checks that native proof assets stay honest and unverified."""
from __future__ import annotations

import json
from pathlib import Path

from labview_ai.bridge.native_adapter import EVIDENCE_SCHEMA
from labview_ai.bridge.registry import REGISTRY_REVISION, node_keys

ROOT = Path(__file__).resolve().parents[2]
NATIVE = ROOT / "native_labview"


def test_no_real_vi_was_fabricated_in_native_labview() -> None:
    assert list(NATIVE.rglob("*.vi")) == []
    assert list(NATIVE.rglob("*.lvproj")) == []
    assert list(NATIVE.rglob("*.lvlib")) == []


def test_candidate_registry_matches_python_and_stays_unverified() -> None:
    data = json.loads((NATIVE / "registry.candidate.json").read_text(encoding="utf-8"))
    assert data["revision"] == REGISTRY_REVISION
    assert data["status"] == "candidate-unverified"
    assert set(data["nodes"]) == set(node_keys())
    for node in data["nodes"].values():
        assert node["native_verified"] is False
        assert node["native_class_name"] is None
        assert node["native_terminal_refs"] is None
        assert node["status"] == "candidate-unverified"


def test_evidence_template_is_pending_not_passed() -> None:
    data = json.loads(
        (NATIVE / "M0_EVIDENCE_TEMPLATE.json").read_text(encoding="utf-8")
    )
    assert data["schema"] == EVIDENCE_SCHEMA
    assert data["m0_passed"] is False
    assert data["labview"]["vi_scripting_enabled"] is False
    assert data["labview"]["bitness"] is None
    assert data["functional_tests"] == []
    assert data["generated_vi_sha256"] == ""
    assert any("OUTSIDE" in item or "outside" in item for item in data["_instructions"])


def test_m0_readme_is_explicitly_not_executed() -> None:
    text = (NATIVE / "README.md").read_text(encoding="utf-8")
    assert "M0 STATUS: NOT EXECUTED" in text
    assert "STOP" in text
    normalized = text.lower().replace("**", "").replace("\n", " ")
    assert "not evidence" in normalized
    assert "set `m0_passed: true` only" in normalized


def test_builder_subset_plan_remains_blocked() -> None:
    text = (NATIVE / "BUILDER_SUBSET_PLAN.md").read_text(encoding="utf-8")
    assert "NOT IMPLEMENTED" in text
    assert "BLOCKED UNTIL M0" in text
    assert "native_verified" in text
    assert "must come from the reviewed M0" in text


def test_m0_worksheet_is_pending() -> None:
    text = (NATIVE / "M0_WORKSHEET.md").read_text(encoding="utf-8")
    assert "Current status: NOT EXECUTED" in text
    assert "Do not guess" in text
    assert "m0_passed" in text
