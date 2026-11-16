"""Background worker behaviour: responsiveness and software-only cancellation."""
from __future__ import annotations

import threading

from fakes import FakeBuilder, FakePlanner, FakeProbe, valid_plan
from qtutil import process_events, transcript_text, wait_until

from labview_ai.ui.health import OllamaStatus


def test_plan_call_runs_off_the_gui_thread_and_ui_stays_responsive(make_window) -> None:
    gate = threading.Event()  # blocks the fake planner until released
    planner = FakePlanner(gate=gate, results=[valid_plan()])
    builder = FakeBuilder()
    window = make_window(planner, builder)

    window.chat_panel.prompt_edit.setPlainText("add two numbers")
    window.chat_panel.plan_button.click()

    # The worker is running: plan is in flight, cancel becomes available.
    assert wait_until(lambda: not window.chat_panel.plan_button.isEnabled())
    assert "plan" in window.active_job_kinds()
    assert window.build_panel.cancel_button.isEnabled()
    assert "PLANNING" in window.build_panel.build_state_text()

    # Responsiveness proof: the event loop still processes while the port blocks.
    process_events(0.05)
    assert window.isVisible()
    assert window.chat_panel.prompt_edit.isEnabled() is False  # busy, but not frozen
    assert window.build_panel.cancel_button.isEnabled()

    gate.set()
    assert wait_until(lambda: "plan" not in window.active_job_kinds())
    assert window.chat_panel.plan_button.isEnabled()
    assert window.chat_panel.current_plan() is not None
    assert builder.calls == []


def test_cancel_during_planning_is_software_only_and_fails_closed(make_window) -> None:
    gate = threading.Event()
    planner = FakePlanner(gate=gate, results=[valid_plan()])
    builder = FakeBuilder()
    window = make_window(planner, builder)

    window.chat_panel.prompt_edit.setPlainText("add two numbers")
    window.chat_panel.plan_button.click()
    assert wait_until(lambda: window.build_panel.cancel_button.isEnabled())

    window.build_panel.cancel_button.click()
    state = window.build_panel.build_state_text()
    assert "CANCEL REQUESTED" in state
    assert "not an emergency stop" in state
    assert "does not stop, brake or make safe any hardware" in state
    assert "not an emergency stop" in transcript_text(window)

    gate.set()
    assert wait_until(lambda: "plan" not in window.active_job_kinds())

    # The cancelled plan never reaches approval or the builder.
    assert window.chat_panel.current_plan() is None
    assert not window.chat_panel.approve_button.isEnabled()
    assert builder.calls == []
    assert window.chat_panel.plan_button.isEnabled()


def test_cancel_button_is_inert_without_an_active_job(make_window) -> None:
    window = make_window(FakePlanner([valid_plan()]), FakeBuilder())
    assert not window.build_panel.cancel_button.isEnabled()
    window.cancel_active_job()
    assert window.active_job_kinds() == ()


def test_builder_failure_keeps_ui_responsive_and_reports_details(make_window) -> None:
    builder = FakeBuilder(error=RuntimeError("bridge directory missing"))
    window = make_window(FakePlanner([valid_plan()]), builder)

    window.chat_panel.prompt_edit.setPlainText("add two numbers")
    window.chat_panel.plan_button.click()
    assert wait_until(lambda: window.chat_panel.reviewed_checkbox.isEnabled())
    window.chat_panel.reviewed_checkbox.setChecked(True)
    window.chat_panel.approve_button.click()

    assert wait_until(lambda: "Builder error" in transcript_text(window))
    assert "bridge directory missing" in window.build_panel.diagnostics_text()
    assert window.chat_panel.plan_button.isEnabled()
    assert not window.build_panel.cancel_button.isEnabled()


def test_status_probe_runs_in_background_and_reports_missing_ollama(make_window) -> None:
    probe = FakeProbe(
        OllamaStatus(
            "not_running",
            "Ollama is not running at 127.0.0.1:11434 (fake). "
            "Planning falls back to the offline template demo (not AI).",
        )
    )
    window = make_window(probe=probe, probe_on_start=True)
    assert wait_until(lambda: probe.calls >= 1)
    assert wait_until(lambda: "NOT RUNNING" in window.ollama_label.text())
    banner = window.chat_panel.banner.text()
    assert "Planner in use" in banner
    assert "offline template demo" in banner
