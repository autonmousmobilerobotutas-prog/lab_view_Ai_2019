"""The main UI can show full robot inventory without touching the builder."""
from __future__ import annotations

from labview_ai.ui.robot_kit_dialog import RobotKitDialog


def test_robot_kit_dialog_is_read_only_and_includes_real_records(make_window) -> None:
    window = make_window()
    assert window.robot_kit_button.text() == "Robot kit"
    window.robot_kit_button.click()
    dialog = window._robot_kit_dialog
    assert isinstance(dialog, RobotKitDialog)
    assert dialog.isVisible()
    assert dialog.catalog_tree.topLevelItemCount() >= 5
    assert dialog.next_steps.topLevelItemCount() >= 8
    assert "read-only" in dialog.windowTitle()
    assert "no motors" not in dialog.windowTitle().lower()
    assert window.chat_panel.current_plan() is None
    dialog.close()
