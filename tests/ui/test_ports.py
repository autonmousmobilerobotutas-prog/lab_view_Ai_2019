"""Unit tests for the UI-owned offline demo ports (no model, no LabVIEW)."""
from __future__ import annotations

from labview_ai.contracts import GenerationRequest
from labview_ai.ui.ports import (
    MockOnlyDemoBuilder,
    OfflineTemplatePlanner,
    looks_like_reference,
)
from labview_ai.ui.states import claim_violations

SAFETY_PROMPT = "Deploy motor 3 to drive the robot arm"
SAFE_PROMPT = "Create a VI with two numeric controls and a numeric indicator that displays their sum"


def test_demo_planner_valid_add_template() -> None:
    planner = OfflineTemplatePlanner()
    plan = planner.plan(GenerationRequest(prompt=SAFE_PROMPT, target="host"))
    assert plan.status == "valid"
    assert plan.spec is not None
    assert plan.spec["vi"]["target"] == "host"
    assert plan.spec["behavior"] == "build_only"
    assert any("template" in note.lower() for note in plan.diagnostics)
    assert any("not ai" in source.lower() for source in plan.provenance)


def test_demo_planner_applies_myrio_target() -> None:
    planner = OfflineTemplatePlanner()
    plan = planner.plan(GenerationRequest(prompt="add two numbers", target="myrio_rt"))
    assert plan.spec is not None
    assert plan.spec["vi"]["target"] == "myrio_rt"


def test_demo_planner_blocks_hardware_requests() -> None:
    planner = OfflineTemplatePlanner()
    plan = planner.plan(GenerationRequest(prompt=SAFETY_PROMPT))
    assert plan.status == "blocked"
    assert plan.spec is None
    assert any("safety gate" in note.lower() for note in plan.diagnostics)


def test_demo_planner_blocks_unknown_prompt_with_offline_reason() -> None:
    planner = OfflineTemplatePlanner()
    plan = planner.plan(GenerationRequest(prompt="write a state machine for the conveyor"))
    assert plan.status == "blocked"
    assert any("ollama" in note.lower() for note in plan.diagnostics)


def test_demo_planner_draft_is_labelled_unvalidated() -> None:
    planner = OfflineTemplatePlanner()
    plan = planner.plan(GenerationRequest(prompt="add two numbers (draft demo)"))
    assert plan.status == "draft"
    assert plan.spec is not None
    assert any("unvalidated" in note.lower() for note in plan.diagnostics)


def test_demo_builder_fails_closed_without_approval() -> None:
    builder = MockOnlyDemoBuilder()
    result = builder.build({"vi": {"name": "X"}}, approved=False)
    assert result.state == "blocked"
    assert not result.artifacts


def test_demo_builder_reports_mock_only_without_artifacts() -> None:
    builder = MockOnlyDemoBuilder()
    result = builder.build({"vi": {"name": "Add_Two_Numbers"}}, approved=True)
    assert result.state == "mock_only"
    assert result.validation_level == "NONE"
    assert result.artifacts == ()
    text = " ".join(result.diagnostics)
    assert "No .vi file was created" in text
    assert claim_violations(text) == []


def test_looks_like_reference_flags_untrusted_content() -> None:
    assert looks_like_reference("see https://example.invalid/x")
    assert looks_like_reference(r"C:\Windows\System32")
    assert not looks_like_reference("create a VI that adds two numbers")
