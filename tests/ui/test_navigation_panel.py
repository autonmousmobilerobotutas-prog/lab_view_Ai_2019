from PySide6.QtCore import QSettings
from qtutil import wait_until


def test_navigation_demo_is_interactive_persistent_and_offline(make_window, monkeypatch, tmp_path):
    settings = QSettings(str(tmp_path / "navigation.ini"), QSettings.Format.IniFormat)
    window = make_window(settings=settings)

    def unexpected(_):
        raise AssertionError("Navigation contacted the controller")

    monkeypatch.setattr(window.myrio_panel, "probe", unexpected)
    window.electrical_panel.motors.item(0, 1).setText("Desk electrical label")
    window.mechanical_panel.corners.item(0, 1).setText("Desk mechanical label")
    window.open_workspace_section("Navigation Simulation")
    panel = window.navigation_panel
    assert window.workspace_tabs.currentWidget() is panel
    assert "SIMULATION ONLY" in panel.banner.text()
    assert "Desk electrical label" in panel.links.toPlainText()
    assert "Desk mechanical label" in panel.links.toPlainText()
    panel.run_button.click()
    assert wait_until(lambda: panel.sim.ticks >= 2)
    panel.pause_button.click()
    assert "Ground truth" in panel.telemetry.text() and "Odometry" in panel.telemetry.text()
    assert not panel.map.grab().isNull()
    panel.add_waypoint(1.4, 1.5)
    panel.save_button.click()
    reopened = make_window(settings=settings).navigation_panel
    assert reopened.sim.scenario.waypoints[-1] == (1.4, 1.5)
    assert window.myrio_panel.result is None
