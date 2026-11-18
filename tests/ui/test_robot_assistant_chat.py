"""Robot questions use grounded local knowledge, never the VI planner or builder."""
from __future__ import annotations

from fakes import FakeBuilder, FakePlanner
from qtutil import transcript_text, wait_until


def test_robot_question_uses_local_catalog_not_vi_builder(make_window) -> None:
    planner = FakePlanner()
    builder = FakeBuilder()
    window = make_window(planner, builder)
    window.chat_panel.prompt_edit.setPlainText("How do I connect MD2 power?")
    window.chat_panel.ask_robot_button.click()

    assert wait_until(lambda: "[Robot assistant]" in transcript_text(window))
    assert wait_until(lambda: "robot" not in window.active_job_kinds())
    transcript = transcript_text(window)
    assert "md2" in transcript.lower()
    assert "Evidence limit" in transcript
    assert "Reference:" in transcript
    assert builder.calls == []
    assert planner.calls == []
    assert window.chat_panel.current_plan() is None


def test_robot_answer_status_does_not_unlock_vi_approval(make_window) -> None:
    window = make_window()
    window.chat_panel.prompt_edit.setPlainText("What is the status of my robot?")
    window.chat_panel.ask_robot_button.click()
    assert wait_until(lambda: "[Robot assistant]" in transcript_text(window))
    assert "unverified" in transcript_text(window)
    assert not window.chat_panel.approve_button.isEnabled()
    assert window.chat_panel.current_plan() is None
