"""Build/validation state rendering, including the MOCK_ONLY honesty rules."""
from __future__ import annotations

from fakes import FakeBuilder, FakePlanner, valid_plan
from qtutil import transcript_text, wait_until

from labview_ai.contracts import BuildResult
from labview_ai.ui.states import (
    MOCK_ONLY_EXPLANATION,
    VALIDATION_LADDER,
    claim_violations,
)

PROMPT = "add two numbers"


def _build_with(window, builder: FakeBuilder) -> None:
    window.chat_panel.prompt_edit.setPlainText(PROMPT)
    window.chat_panel.plan_button.click()
    assert wait_until(lambda: window.chat_panel.current_plan() is not None)
    window.chat_panel.reviewed_checkbox.setChecked(True)
    window.chat_panel.approve_button.click()
    assert wait_until(lambda: len(builder.calls) == 1)
    assert wait_until(lambda: "build" not in window.active_job_kinds())


def _all_window_text(window) -> str:
    parts = [
        window.build_panel.build_state_text(),
        window.build_panel.diagnostics_text(),
        window.build_panel.validation_text(),
        window.chat_panel.plan_status_label.text(),
        transcript_text(window),
    ]
    return "\n".join(parts)


def test_mock_only_state_is_never_described_as_generated_vi(make_window) -> None:
    builder = FakeBuilder([BuildResult(job_id="j1", state="mock_only")])
    window = make_window(FakePlanner([valid_plan()]), builder)
    _build_with(window, builder)

    text = _all_window_text(window)
    assert "MOCK_ONLY" in text
    assert "No .vi file was created" in text
    assert claim_violations(text) == []
    # Artifacts must explicitly say nothing was produced.
    assert "none — no files were produced" in window.build_panel.artifacts.item(0).text()


def test_mock_only_never_advances_the_validation_ladder(make_window) -> None:
    builder = FakeBuilder([BuildResult(job_id="j1", state="mock_only")])
    window = make_window(FakePlanner([valid_plan()]), builder)
    _build_with(window, builder)

    assert window.build_panel.validation_text().startswith("NONE")
    rows = [
        window.build_panel.ladder.topLevelItem(i).text(1)
        for i in range(window.build_panel.ladder.topLevelItemCount())
    ]
    assert len(rows) == len(VALIDATION_LADDER)
    assert rows[0].startswith("current")
    assert all(row.startswith("not evidenced") for row in rows[1:])


def test_completed_native_build_shows_evidence_level(make_window) -> None:
    builder = FakeBuilder(
        [
            BuildResult(
                job_id="j2",
                state="completed",
                validation_level="LABVIEW_LOADABLE",
                artifacts=("generated/j2/Add_Two_Numbers.vi",),
                diagnostics=("inspector reopened the VI",),
            )
        ]
    )
    window = make_window(FakePlanner([valid_plan()]), builder)
    _build_with(window, builder)

    assert "COMPLETED" in window.build_panel.build_state_text()
    assert "LABVIEW_LOADABLE" in window.build_panel.validation_text()
    assert window.build_panel.artifacts.item(0).text().endswith(".vi")
    rows = [
        window.build_panel.ladder.topLevelItem(i).text(1)
        for i in range(window.build_panel.ladder.topLevelItemCount())
    ]
    assert rows[0].startswith("evidenced")
    assert rows[3].startswith("current")
    assert rows[6].startswith("not evidenced")


def test_failed_and_blocked_results_show_textual_errors(make_window) -> None:
    builder = FakeBuilder(
        [
            BuildResult(job_id="j3", state="failed", diagnostics=("builder crashed",)),
            BuildResult(job_id="j4", state="blocked", diagnostics=("missing subVI",)),
        ]
    )
    window = make_window(FakePlanner([valid_plan(), valid_plan()]), builder)

    _build_with(window, builder)
    assert "FAILED" in window.build_panel.build_state_text()
    assert "builder crashed" in window.build_panel.diagnostics_text()

    window.chat_panel.prompt_edit.setPlainText(PROMPT)
    window.chat_panel.plan_button.click()
    assert wait_until(
        lambda: window.chat_panel.plan_button.isEnabled()
        and window.chat_panel.reviewed_checkbox.isEnabled()
    )
    window.chat_panel.reviewed_checkbox.setChecked(True)
    window.chat_panel.approve_button.click()
    assert wait_until(lambda: len(builder.calls) == 2)
    assert wait_until(lambda: "build" not in window.active_job_kinds())

    assert "BLOCKED" in window.build_panel.build_state_text()
    assert "missing subVI" in window.build_panel.diagnostics_text()


def test_cancelled_build_result_is_labelled_software_only(make_window) -> None:
    builder = FakeBuilder([BuildResult(job_id="j5", state="cancelled")])
    window = make_window(FakePlanner([valid_plan()]), builder)
    _build_with(window, builder)

    state = window.build_panel.build_state_text()
    assert "CANCELLED" in state
    assert "not an emergency stop" in state
    assert claim_violations(state) == []


def test_mock_only_explanation_constant_is_truthful() -> None:
    assert "No .vi file was created" in MOCK_ONLY_EXPLANATION
    assert claim_violations(MOCK_ONLY_EXPLANATION) == []
