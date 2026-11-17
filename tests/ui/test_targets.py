"""Target selection (host vs myrio_rt) and explicit support/unsupported state."""
from __future__ import annotations

from fakes import FakeBuilder, FakePlanner, valid_plan
from qtutil import wait_until

TARGETS = {"host", "myrio_rt"}


def test_target_selector_offers_both_targets(make_window) -> None:
    window = make_window()
    values = {
        window.target_combo.itemData(index) for index in range(window.target_combo.count())
    }
    assert values == TARGETS
    assert window.target_combo.accessibleName() == "Target selector"
    assert window.target() == "host"


def test_switching_target_updates_panels_and_support_notes(make_window) -> None:
    window = make_window()
    window.set_target("myrio_rt")

    assert window.target() == "myrio_rt"
    assert window.build_panel.target_value.text() == "myrio_rt"
    note = window.build_panel.target_note.text()
    assert "build-only" in note
    assert "supervised hardware process" in note
    # Panel and tree stay in sync.
    assert window.project_panel.target() == "myrio_rt"
    assert "myrio_rt" in window.project_panel.note_text()


def test_project_tree_selection_drives_target(make_window) -> None:
    window = make_window()
    tree = window.project_panel.tree()
    tree.setCurrentItem(window.project_panel.target_item("myrio_rt"))
    assert window.target() == "myrio_rt"
    tree.setCurrentItem(window.project_panel.target_item("host"))
    assert window.target() == "host"


def test_read_only_project_folder_does_not_change_target(make_window) -> None:
    window = make_window()
    window.set_target("myrio_rt")
    tree = window.project_panel.tree()
    project_root = window.project_panel.project_folder_item()
    tree.setCurrentItem(project_root.child(0))  # "Verified VIs"
    assert window.target() == "myrio_rt"


def test_native_build_capability_is_stated_as_unavailable_or_unverified(make_window) -> None:
    window = make_window()
    text = window.labview_label.text()
    assert "Native VI build" in text
    assert "UNAVAILABLE" in text or "UNVERIFIED" in text
    assert window.project_panel.note_text()  # support note rendered too


def test_plan_request_carries_the_selected_target(make_window) -> None:
    planner = FakePlanner([valid_plan("myrio_rt")])
    window = make_window(planner, FakeBuilder())
    window.set_target("myrio_rt")
    window.chat_panel.prompt_edit.setPlainText("add two numbers")
    window.chat_panel.plan_button.click()
    assert wait_until(lambda: window.chat_panel.current_plan() is not None)
    assert planner.calls[0].target == "myrio_rt"
    assert window.build_panel.target_value.text() == "myrio_rt"
