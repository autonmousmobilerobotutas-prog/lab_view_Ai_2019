from threading import Event

from PySide6.QtCore import QSettings, QTimer
from qtutil import wait_until

from labview_ai.ui import mechanical_panel


def test_assembly_import_save_reload_and_invalidate_review(make_window, tmp_path):
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    window = make_window(settings=settings)
    window.open_workspace_section("Mechanical Engineering")
    panel = window.mechanical_panel
    assert panel is window.workspace_tabs.currentWidget()
    path = tmp_path / "reference.obj"
    path.write_text("v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n")
    panel.import_path(path, "motor_mount", "mm", "Team reference", "Authorized local use")
    event = []
    QTimer.singleShot(0, lambda: event.append(True))
    assert wait_until(lambda: event and len(panel.assets) == 1)
    assert panel.canvas.selected == 0
    panel.pose_edits[0].setValue(15)
    panel.apply_pose.click()
    assert panel.canvas.parts[0].mesh.faces[0][0] == (15, 0, 0)
    panel.stage.setCurrentText("Reference CAD inspected")
    panel.evidence.setText("Review record")
    panel.record_button.click()
    assert "Reference CAD inspected" in panel.review_status.text()
    panel.save_button.click()

    second = make_window(settings=settings)
    second.open_workspace_section("Mechanical Engineering")
    restored = second.mechanical_panel
    assert wait_until(lambda: len(restored.canvas.parts) == 1)
    assert restored.assets[0].translation == (15, 0, 0)
    assert restored.assets[0].source == "Team reference"
    assert "Reference CAD inspected" in restored.review_status.text()
    restored.measurements.item(0, 0).setText("Bracket thickness")
    assert "Proposed" in restored.review_status.text()

    path.write_text("v 0 0 0\nv 2 0 0\nv 0 1 0\nf 1 2 3\n")
    restored.reload_button.click()
    assert wait_until(lambda: len(restored.canvas.parts) == 0 and bool(restored.errors))
    assert restored.assets[0].source == "Team reference"
    assert not restored.record_button.isEnabled()


def test_import_keeps_event_loop_available_without_device_access(
    make_window, monkeypatch, tmp_path
):
    window = make_window()
    panel = window.mechanical_panel
    entered, finished = Event(), Event()
    original = mechanical_panel._load_scene

    def slow_load(*args):
        entered.set()
        finished.wait(3)
        return original(*args)

    def unexpected(_):
        raise AssertionError("Mechanical assembly attempted a hardware operation")

    monkeypatch.setattr(mechanical_panel, "_load_scene", slow_load)
    monkeypatch.setattr(window.myrio_panel, "probe", unexpected)
    path = tmp_path / "mesh.obj"
    path.write_text("v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n")
    panel.import_path(path, "frame", "mm", "test evidence", "test fixture")
    try:
        assert wait_until(entered.is_set)
        advanced = []
        QTimer.singleShot(0, lambda: advanced.append(True))
        assert wait_until(lambda: advanced and not panel.import_button.isEnabled())
    finally:
        finished.set()
    assert wait_until(lambda: len(panel.assets) == 1)
    assert window.myrio_panel.result is None
