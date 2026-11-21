"""Workspace behavior and stale-approval regression checks."""
from fakes import FakeBuilder, FakePlanner, valid_plan
from qtutil import wait_until

from labview_ai.workspace import SessionStore


def test_validation_and_native_request_never_call_mock_builder(make_window):
    window = make_window(FakePlanner([valid_plan()]))
    window.chat_panel.prompt_edit.setPlainText("Add two numbers")
    window.start_plan()
    assert wait_until(lambda: window.chat_panel.current_plan() is not None)
    window.chat_panel.validate_button.click()
    assert "SPEC_VALID" in window.build_panel.diagnostics_text()
    window.chat_panel.reviewed_checkbox.setChecked(True)
    window.chat_panel.native_button.click()
    assert "NATIVE" in window.build_panel.diagnostics_text()
    assert window._builder.calls == []

def _approved(window):
    window.chat_panel.prompt_edit.setPlainText("add two numbers")
    window.start_plan()
    assert wait_until(lambda: window.chat_panel.current_plan() is not None)
    window.chat_panel.reviewed_checkbox.setChecked(True)


def test_target_change_invalidates_existing_plan(make_window):
    builder = FakeBuilder()
    window = make_window(FakePlanner([valid_plan()]), builder)
    _approved(window)
    window.set_target("myrio_rt")
    window.start_build()
    assert builder.calls == []
    assert window.chat_panel.current_plan() is None


def test_prompt_edit_invalidates_existing_plan(make_window):
    builder = FakeBuilder()
    window = make_window(FakePlanner([valid_plan()]), builder)
    _approved(window)
    window.chat_panel.prompt_edit.setPlainText("another request")
    window.start_build()
    assert builder.calls == []
    assert window.chat_panel.current_plan() is None


def test_failed_replan_cannot_build_previous_candidate(make_window):
    builder = FakeBuilder()
    planner = FakePlanner([valid_plan()])
    window = make_window(planner, builder)
    _approved(window)
    planner._error = RuntimeError("planned failure")
    window.chat_panel.prompt_edit.setPlainText("add two numbers again")
    window.start_plan()
    assert wait_until(lambda: "plan" not in window.active_job_kinds())
    window.chat_panel.reviewed_checkbox.setChecked(True)
    window.start_build()
    assert builder.calls == []
    assert window.chat_panel.current_plan() is None


def test_workspace_exposes_component_layout_and_history_pages(make_window):
    window = make_window()
    titles = [window.workspace_tabs.tabText(i) for i in range(window.workspace_tabs.count())]
    assert titles == ["Assistant", "Components", "Layout", "History", "Overview",
                      "Research & Sources", "myRIO Connection", "Sensor Diagnostics",
                      "Electrical Engineering", "Mechanical Engineering", "Navigation Simulation",
                      "Vision Simulation", "Manipulation Simulation", "Autonomous Mission Simulation"]
    assert window.inspector_tabs.count() == 2


def test_new_session_drops_candidate_and_approval(make_window):
    builder = FakeBuilder()
    window = make_window(FakePlanner([valid_plan()]), builder)
    _approved(window)
    window.new_session()
    window.start_build()
    assert builder.calls == []
    assert window.chat_panel.current_plan() is None


def test_saved_session_restores_text_without_build_approval(make_window, tmp_path):
    store = SessionStore(tmp_path / "sessions.sqlite3")
    window = make_window(session_store=store)
    window.chat_panel.prompt_edit.setPlainText("Where should the battery go?")
    window.start_robot_question()
    assert wait_until(lambda: "robot" not in window.active_job_kinds())
    session_id = store.list_sessions()[0].id

    window.restore_session(session_id)

    assert "Where should the battery go?" in window.chat_panel.transcript.item(0).text()
    assert window.chat_panel.current_plan() is None
    assert not window.chat_panel.reviewed_checkbox.isChecked()
    assert not window.chat_panel.approve_button.isEnabled()
