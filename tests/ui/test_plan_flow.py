"""Plan → approval → build flow, including the mandatory approval gate."""
from __future__ import annotations

from fakes import FakeBuilder, FakePlanner, blocked_plan, draft_plan, valid_plan
from qtutil import list_text, transcript_text, wait_until

PROMPT = "Create a VI with two numeric controls and a numeric indicator that displays their sum"


def _submit(window, prompt: str = PROMPT) -> None:
    window.chat_panel.prompt_edit.setPlainText(prompt)
    window.chat_panel.plan_button.click()


def test_happy_path_requires_approval_before_builder_call(make_window) -> None:
    planner = FakePlanner([valid_plan()])
    builder = FakeBuilder()
    window = make_window(planner, builder)

    _submit(window)
    assert wait_until(lambda: window.chat_panel.current_plan() is not None)

    # Plan stage only: the builder must NOT have been called at prompt submission.
    assert builder.calls == []
    assert window.chat_panel.current_plan().status == "valid"
    assert "VALID" in window.chat_panel.plan_status_label.text()
    assert "Approval is required" in transcript_text(window)

    # Approval is mandatory: checkbox unticked → approve disabled.
    assert not window.chat_panel.approve_button.isEnabled()
    window.chat_panel.reviewed_checkbox.setChecked(True)
    assert window.chat_panel.approve_button.isEnabled()

    window.chat_panel.approve_button.click()
    assert wait_until(lambda: len(builder.calls) == 1)
    assert wait_until(lambda: "build" not in window.active_job_kinds())

    assert builder.calls[0]["approved"] is True
    assert builder.calls[0]["spec"]["vi"]["name"] == "Add_Two_Numbers"
    assert "MOCK_ONLY" in window.build_panel.build_state_text()
    assert "not an emergency" not in window.build_panel.build_state_text()


def test_blocked_plan_never_reaches_the_builder(make_window) -> None:
    planner = FakePlanner([blocked_plan()])
    builder = FakeBuilder()
    window = make_window(planner, builder)

    _submit(window, "write something impossible")
    assert wait_until(lambda: window.chat_panel.current_plan() is not None)

    plan = window.chat_panel.current_plan()
    assert plan.status == "blocked"
    assert "BLOCKED" in window.chat_panel.plan_status_label.text()
    assert "BLOCKED" in window.build_panel.plan_status_value.text()

    # Even a determined user cannot approve: checkbox and button stay disabled.
    window.chat_panel.reviewed_checkbox.setChecked(True)
    assert not window.chat_panel.approve_button.isEnabled()
    window.chat_panel.approveRequested.emit()  # stray signal must fail closed
    assert builder.calls == []
    assert "node key not in registry" in list_text(window.chat_panel.diagnostics_list)


def test_draft_plan_is_not_buildable(make_window) -> None:
    planner = FakePlanner([draft_plan()])
    builder = FakeBuilder()
    window = make_window(planner, builder)

    _submit(window, "add two numbers (unvalidated candidate)")
    assert wait_until(lambda: window.chat_panel.current_plan() is not None)

    assert "DRAFT" in window.chat_panel.plan_status_label.text()
    assert not window.chat_panel.reviewed_checkbox.isEnabled()
    assert not window.chat_panel.approve_button.isEnabled()
    assert builder.calls == []


def test_empty_prompt_is_rejected_without_calling_planner(make_window) -> None:
    planner = FakePlanner([valid_plan()])
    builder = FakeBuilder()
    window = make_window(planner, builder)

    _submit(window, "   ")
    assert wait_until(lambda: "Nothing to plan" in transcript_text(window))
    assert planner.calls == []
    assert builder.calls == []


def test_planner_exception_shows_error_details_and_keeps_ui_alive(make_window) -> None:
    planner = FakePlanner(error=RuntimeError("local model exploded"))
    builder = FakeBuilder()
    window = make_window(planner, builder)

    _submit(window)
    assert wait_until(lambda: "Planning error" in transcript_text(window))

    diagnostics = window.build_panel.diagnostics_text()
    assert "RuntimeError: local model exploded" in diagnostics
    assert "Traceback" in diagnostics
    assert "FAILED" in window.build_panel.build_state_text()
    # Controls are usable again for a retry.
    assert window.chat_panel.plan_button.isEnabled()
    assert builder.calls == []


def test_new_plan_clears_previous_approval(make_window) -> None:
    planner = FakePlanner([valid_plan(), valid_plan()])
    builder = FakeBuilder()
    window = make_window(planner, builder)

    _submit(window)
    assert wait_until(lambda: window.chat_panel.current_plan() is not None)
    window.chat_panel.reviewed_checkbox.setChecked(True)
    assert window.chat_panel.approve_button.isEnabled()

    window.chat_panel.revise_button.click()
    assert not window.chat_panel.approve_button.isEnabled()
    assert not window.chat_panel.reviewed_checkbox.isChecked()
    assert builder.calls == []

    _submit(window)
    assert wait_until(lambda: window.chat_panel.current_plan() is not None)
    assert not window.chat_panel.reviewed_checkbox.isChecked()
    assert "NOT APPROVED" in window.build_panel.approval_value.text()


def test_planner_receives_prompt_and_selected_target(make_window) -> None:
    planner = FakePlanner([valid_plan("myrio_rt")])
    builder = FakeBuilder()
    window = make_window(planner, builder)
    window.set_target("myrio_rt")

    _submit(window, "add two numbers")
    assert wait_until(lambda: window.chat_panel.current_plan() is not None)

    assert len(planner.calls) == 1
    assert planner.calls[0].target == "myrio_rt"
    assert planner.calls[0].prompt == "add two numbers"
    assert window.chat_panel.current_plan().spec["vi"]["target"] == "myrio_rt"


def test_links_in_messages_are_displayed_but_never_followed(make_window) -> None:
    window = make_window()
    window.chat_panel.append_message("planner", "see https://example.invalid/spec for details")
    text = transcript_text(window)
    assert "https://example.invalid/spec" in text
    assert "never opened by this app" in text
