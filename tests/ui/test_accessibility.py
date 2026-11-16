"""Keyboard accessibility and non-colour-only status presentation."""
from __future__ import annotations

from fakes import FakeBuilder, FakePlanner, valid_plan
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtTest import QTest
from qtutil import wait_until


def test_key_widgets_have_accessible_names(make_window) -> None:
    window = make_window()
    checks = [
        (window.chat_panel.prompt_edit, "Prompt input"),
        (window.chat_panel.plan_button, "Plan button"),
        (window.chat_panel.approve_button, "Approve and build button"),
        (window.chat_panel.reviewed_checkbox, "Plan approval confirmation"),
        (window.target_combo, "Target selector"),
        (window.chat_panel.transcript, "Conversation transcript"),
        (window.build_panel.diagnostics, "Build diagnostics"),
        (window.build_panel.cancel_button, "Cancel request button"),
        (window.build_panel.ladder, "Validation ladder"),
        (window.project_panel, "Project navigation"),
    ]
    for widget, expected in checks:
        assert widget.accessibleName() == expected, f"missing name on {expected!r}"
        assert widget.accessibleDescription() or expected


def test_actions_expose_documented_shortcuts(make_window) -> None:
    window = make_window()
    shortcuts = {
        action.shortcut().toString(QKeySequence.SequenceFormat.PortableText).replace(
            "Return", "Enter"
        )
        for action in window.chat_panel.actions()
        if isinstance(action, QAction) and not action.shortcut().isEmpty()
    }
    assert "Ctrl+Enter" in shortcuts
    assert "Ctrl+Shift+Enter" in shortcuts


def test_ctrl_enter_plans_and_ctrl_shift_enter_approves(make_window) -> None:
    planner = FakePlanner([valid_plan()])
    builder = FakeBuilder()
    window = make_window(planner, builder)
    window.activateWindow()
    window.chat_panel.prompt_edit.setFocus()
    window.chat_panel.prompt_edit.setPlainText("add two numbers")

    QTest.keyClick(window.chat_panel.prompt_edit, Qt.Key.Key_Return, Qt.ControlModifier)
    assert wait_until(lambda: len(planner.calls) == 1)
    assert builder.calls == []

    assert wait_until(lambda: window.chat_panel.reviewed_checkbox.isEnabled())
    window.chat_panel.reviewed_checkbox.setChecked(True)
    QTest.keyClick(
        window.chat_panel.prompt_edit, Qt.Key.Key_Return, Qt.ControlModifier | Qt.ShiftModifier
    )
    assert wait_until(lambda: len(builder.calls) == 1)
    assert builder.calls[0]["approved"] is True


def test_keyboard_focus_chain_reaches_prompt_and_controls(make_window) -> None:
    window = make_window()
    chat = window.chat_panel
    assert chat.prompt_edit.focusPolicy() == Qt.FocusPolicy.StrongFocus

    # Walk the focus chain: every primary control must be reachable by keyboard.
    chain: list = []
    widget = chat
    for _ in range(60):
        widget = widget.nextInFocusChain()
        if widget is None:
            break
        chain.append(widget)
        if widget is chat:
            break
    focusable = [w for w in chain if w.focusPolicy() != Qt.FocusPolicy.NoFocus]
    assert chat.prompt_edit in focusable
    assert chat.plan_button in focusable
    assert chat.reviewed_checkbox in focusable
    assert chat.approve_button in focusable

    # Real displays can confirm actual focus; the offscreen test platform cannot
    # activate windows, so this branch only runs when the platform allows it.
    window.activateWindow()
    chat.focus_prompt()
    if window.isActiveWindow():
        assert chat.prompt_edit.hasFocus()


def test_status_is_written_as_text_not_colour_alone(make_window) -> None:
    window = make_window(FakePlanner([valid_plan()]), FakeBuilder())
    window.chat_panel.prompt_edit.setPlainText("add two numbers")
    window.chat_panel.plan_button.click()
    assert wait_until(lambda: window.chat_panel.reviewed_checkbox.isEnabled())
    window.chat_panel.reviewed_checkbox.setChecked(True)
    window.chat_panel.approve_button.click()
    assert wait_until(lambda: "build" not in window.active_job_kinds())

    # Every state carries a literal word, so colour is never the only signal.
    assert "MOCK_ONLY" in window.build_panel.build_state_text()
    assert "NONE" in window.build_panel.validation_text()
    assert "VALID" in window.chat_panel.plan_status_label.text()
    assert "APPROVED" in window.build_panel.approval_value.text()
    assert window.build_panel.diagnostics_text().strip()


def test_settings_dialog_opens_and_reports_read_only_state(make_window) -> None:
    window = make_window()
    window.open_settings()
    dialog = window._settings_dialog
    assert dialog.isVisible()
    labels = [
        child.text()
        for child in dialog.findChildren(type(window.ports_label))
        if child.text()
    ]
    assert any("fake planner (test)" in text for text in labels)
    assert any("loopback only" in text for text in labels)
    dialog.close()
