"""Whole-robot deterministic assistant never fabricates verification or power output."""

from __future__ import annotations

import json

import pytest

from labview_ai.robot import answer_question
from labview_ai.robot.__main__ import main


def test_replies_to_component_query_with_grounded_references() -> None:
    reply = answer_question("How do I connect MD2 power?")
    assert reply.intent == "component_lookup"
    assert "md2" in reply.components
    assert any("https://" in source for source in reply.sources)
    assert any("qualified reviewer" in note for note in reply.caveats)
    assert "unverified" in reply.answer
    assert all("password" not in source for source in reply.sources)


def test_project_status_explicitly_says_no_hardware_proof() -> None:
    reply = answer_question("What is the status of my robot project?")
    assert reply.intent == "project_status"
    assert "unverified" in reply.answer
    assert "hardware" in " ".join(reply.caveats).lower()
    assert reply.components == ()


def test_unknown_query_cannot_invent_a_part() -> None:
    reply = answer_question("quantum dandelion")
    assert reply.intent == "not_in_catalog"
    assert reply.components == ()
    assert reply.sources == ()


def test_help_does_not_include_fabricated_wiring_pins() -> None:
    reply = answer_question("wire the myrio")
    assert "myrio" in reply.components
    assert "pin map" in " ".join(reply.caveats)
    assert "unverified" in reply.answer


@pytest.mark.parametrize("question", ["", " ", "X" * 501])
def test_question_limits(question: str) -> None:
    with pytest.raises(ValueError):
        answer_question(question)


def test_cli_status_and_ask(capsys) -> None:
    assert main(["status"]) == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["hardware_tests_claimed_passed"] == 0
    assert main(["ask", "myRIO"]) == 0
    reply = json.loads(capsys.readouterr().out)
    assert reply["intent"] == "component_lookup"
    assert "myrio" in reply["components"]


def test_cli_ask_uses_selected_custom_catalog(tmp_path, capsys) -> None:
    from labview_ai.robot import load_catalog

    catalog = load_catalog()
    myrio = next(item for item in catalog["components"] if item["id"] == "myrio")
    myrio["name"] = "Custom lab controller"
    path = tmp_path / "custom-kit.json"
    path.write_text(json.dumps(catalog), encoding="utf-8")

    assert main(["--catalog", str(path), "ask", "myRIO"]) == 0
    reply = json.loads(capsys.readouterr().out)
    assert "Custom lab controller" in reply["answer"]


def test_structured_engineering_fields_preserve_existing_answer_contract() -> None:
    reply = answer_question("What is the myRIO used for?")
    payload = reply.to_dict()

    assert payload["answer"]
    assert payload["components"] == ("myrio",)
    assert payload["applications"]
    assert payload["compatibility"]
    assert payload["risks"]
    assert payload["unknowns"]
    assert payload["verification_steps"]
    assert payload["evidence_ids"]


@pytest.mark.parametrize("query", [
    "The motor label says ABC-99, not 62688. What are the dimensions?",
    "Motor model QX42: what is its shaft size?",
    "Can I use the 62688 mount dimensions? Our motor label is B-123.",
])
def test_unknown_label_does_not_inherit_candidate_geometry(query) -> None:
    reply = answer_question(query)
    assert reply.intent == "identity_mismatch"
    assert "31 mm" not in json.dumps(reply.to_dict())
    assert "6 mm" not in json.dumps(reply.to_dict())


def test_driver_lookup_is_focused_and_shows_claims() -> None:
    role = answer_question("What does the MD2 motor driver do?")
    assert role.evidence_ids == ("MD2-TWO-CHANNELS",)
    assert "two" in role.answer
    power = answer_question("Is MD2 J7 or J8 for motor power?")
    assert power.evidence_ids == ("MD2-POWER-DOMAINS",)
    assert "J7 motor-battery" in power.answer and "J8 servo" in power.answer
    motor = answer_question("62688 motor specifications")
    assert "8.7 A" in motor.answer and "only if" in motor.answer


def test_reduced_legacy_catalog_keeps_sources_and_actions() -> None:
    from labview_ai.robot import load_catalog, validate_catalog

    catalog = load_catalog()
    controller = next(item for item in catalog["components"] if item["id"] == "myrio")
    controller.pop("aliases", None)
    controller.pop("part_numbers", None)
    catalog["components"] = [controller]
    catalog["sources"] = [s for s in catalog["sources"] if s["id"] in controller["evidence"]]
    reply = answer_question("myRIO", catalog=validate_catalog(catalog))
    assert controller["next_action"] in reply.next_actions
    assert reply.sources
    assert not reply.evidence_ids
