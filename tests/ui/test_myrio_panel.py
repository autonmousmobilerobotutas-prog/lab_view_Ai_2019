import json
import threading

from PySide6.QtCore import QTimer
from qtutil import wait_until

from labview_ai.robot.myrio import ProbeResult
from labview_ai.ui import myrio_panel


def test_click_runs_asynchronously_and_failure_clears_identity(make_window):
    window = make_window()
    window.open_workspace_section("myRIO Connection")
    panel = window.myrio_panel
    assert window.workspace_tabs.currentWidget() is panel
    entered, finish = threading.Event(), threading.Event()

    def read(address):
        entered.set()
        finish.wait(2)
        return ProbeResult("responded", "2026-11-20T08:00:00+00:00", address, "NI myRIO-1900")

    panel.probe = read
    panel.address.setText("172.22.11.2")
    panel.test_button.click()
    assert wait_until(entered.is_set)
    advanced = []
    QTimer.singleShot(0, lambda: advanced.append(True))
    try:
        assert wait_until(lambda: advanced and not panel.test_button.isEnabled())
    finally:
        finish.set()
    assert wait_until(lambda: panel.test_button.isEnabled())
    assert "NI myRIO-1900" in panel.identity.text()

    panel.probe = lambda address: ProbeResult("disconnected", "2026-11-20T08:01:00+00:00", address)
    panel.test_button.click()
    assert wait_until(lambda: panel.test_button.isEnabled())
    assert "Disconnected" in panel.connection.text()
    assert "NI myRIO-1900" not in panel.identity.text()
    assert "08:00:00" in panel.last_success.text()
    panel.address.setText("192.168.0.2")
    assert panel.last_success.text() == "—"


def test_export_button_writes_redacted_json(make_window, monkeypatch, tmp_path):
    panel = make_window().myrio_panel
    path = tmp_path / "myrio-report.json"
    panel.result = ProbeResult(
        "responded",
        "2026-11-20T05:25:18+00:00",
        "172.22.11.2",
        "myRIO-1900",
        "private string",
    )
    monkeypatch.setattr(myrio_panel.QFileDialog, "getSaveFileName", lambda *args: (str(path), ""))
    panel.export_button.click()
    data = path.read_text(encoding="utf-8")
    assert json.loads(data)["connection_test"] == "responded"
    assert "172.22.11.2" not in data
    assert "private string" not in data
