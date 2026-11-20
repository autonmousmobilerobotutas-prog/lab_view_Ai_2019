import json
from dataclasses import asdict

from PySide6.QtCore import QSettings, QTimer
from qtutil import wait_until

from labview_ai.robot.electrical import Driver, ElectricalPlan, Motor, Rail
from labview_ai.ui.electrical_panel import SETTINGS_KEY


def test_electrical_workspace_persists_rows_and_reviews_saved_sensor_claims(
    make_window,
    tmp_path,
    monkeypatch,
):
    from labview_ai.robot import myrio

    def unexpected(*args, **kwargs):
        raise AssertionError("Electrical review called the controller transport")

    monkeypatch.setattr(myrio, "bounded_ni_read", unexpected)
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    window = make_window(settings=settings)
    sensor = window.sensor_panel
    sensor.reservation_checks["MXP A/MD2 encoder 0 already allocated"].setChecked(True)
    sensor.save_button.click()
    window.open_workspace_section("Electrical Engineering")
    panel = window.electrical_panel
    assert window.workspace_tabs.currentWidget() is panel
    panel.tabs.setCurrentIndex(1)
    panel.add_driver_button.click()
    values = ("B1", "Studica MXP-MD2", "rev 1", "MXP A", "2", "8", "16", "10", "revision sheet")
    for col, value in enumerate(values):
        panel.drivers.item(0, col).setText(value)
    panel.tabs.setCurrentIndex(0)
    panel.motors.item(0, 2).setText("B1")
    panel.motors.item(0, 3).setText("0")
    panel.motors.item(0, 5).setText("MD2 channel")
    panel.review_button.click()
    loop = []
    QTimer.singleShot(0, lambda: loop.append(True))
    assert wait_until(lambda: loop and "MXP A/DIO1" in panel.findings.toPlainText())
    assert "Physical verification pending" in panel.status.text()
    panel.save_button.click()
    reopened = make_window(settings=settings).electrical_panel
    assert reopened.drivers.item(0, 0).text() == "B1"
    assert reopened.motors.item(0, 2).text() == "B1"


def test_desk_review_is_invalidated_when_sensor_reservations_change(make_window, tmp_path):
    settings = QSettings(str(tmp_path / "review.ini"), QSettings.Format.IniFormat)
    plan = ElectricalPlan(
        drivers=tuple(
            Driver(side, "MD2", "r1", f"MXP {side}", "2", "8", "16", "8", "source")
            for side in ("A", "B")
        ),
        motors=tuple(
            Motor(
                slot,
                slot,
                "A" if i < 2 else "B",
                str(i % 2),
                "",
                "MD2 channel",
                "motor",
                "forward",
                "12",
                "2",
                "4",
                "source",
            )
            for i, slot in enumerate(("FL", "FR", "RL", "RR"))
        ),
        rails=(
            Rail("motor", "battery", "11", "10", "12", "20", "", "source"),
            Rail("logic", "logic regulator", "7", "6", "8", "4", "1", "source"),
        ),
    )
    settings.setValue(SETTINGS_KEY, json.dumps(asdict(plan)))
    window = make_window(settings=settings)
    panel = window.electrical_panel
    panel.reviewer.setText("Project reviewer")
    panel.review_record_button.click()
    panel.save_button.click()
    reopened = make_window(settings=settings)
    assert "Desk reviewed by Project reviewer" in reopened.electrical_panel.status.text()
    reopened.open_workspace_section("Sensor Diagnostics")
    reopened.sensor_panel.reservation_checks["MXP A/Entire connector in use"].setChecked(True)
    reopened.open_workspace_section("Electrical Engineering")
    assert "Desk review pending" in reopened.electrical_panel.status.text()
    assert not reopened.electrical_panel.review_record_button.isEnabled()
