import csv

from qtutil import wait_until

from labview_ai.ui import sensor_panel


def test_sensor_workspace_saves_config_and_exports_simulation(make_window, monkeypatch, tmp_path):
    from PySide6.QtCore import QSettings

    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    window = make_window(settings=settings)
    window.open_workspace_section("Sensor Diagnostics")
    panel = window.sensor_panel
    assert window.workspace_tabs.currentWidget() is panel
    assert "NOT WIRED" in panel.hardware.text()
    panel.model.setText("Lab inventory label")
    panel.save_button.click()
    assert make_window(settings=settings).sensor_panel.model.text() == "Lab inventory label"

    panel.rate.setValue(20)
    panel.simulate_button.click()
    panel.record_button.click()
    assert wait_until(lambda: len(panel.recording) >= 2)
    assert "SIMULATED" in panel.readings.text()
    assert len(panel.chart.samples) >= 2
    panel.record_button.click()
    path = tmp_path / "recording.csv"
    monkeypatch.setattr(sensor_panel.QFileDialog, "getSaveFileName", lambda *args: (str(path), ""))
    panel.export_button.click()
    with path.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert rows and {row["origin"] for row in rows} == {"SIMULATED"}
    assert "NOT WIRED" in panel.hardware.text()


def test_saved_reservations_flag_ir_conflict_and_webcam_is_a_placeholder(make_window, tmp_path):
    from PySide6.QtCore import QSettings

    settings = QSettings(str(tmp_path / "wiring.ini"), QSettings.Format.IniFormat)
    panel = make_window(settings=settings).sensor_panel
    panel.inventory.setCurrentIndex(panel.inventory.findData("infrared"))
    panel.route.setCurrentText("MXP A · AI0")
    path = "MXP A/MD2 M0 current sense (J12)"
    panel.reservation_checks[path].setChecked(True)
    assert "Conflict: MXP A/AI0" in panel.review.text()
    panel.save_button.click()
    reopened = make_window(settings=settings).sensor_panel
    reopened.inventory.setCurrentIndex(reopened.inventory.findData("infrared"))
    assert reopened.reservation_checks[path].isChecked()
    assert "Conflict: MXP A/AI0" in reopened.review.text()
    reopened.inventory.setCurrentIndex(reopened.inventory.findData("webcam"))
    reopened.simulate_button.click()
    assert "SIMULATED · no camera feed" in reopened.readings.text()
    assert reopened.chart.grab().width() > 0
