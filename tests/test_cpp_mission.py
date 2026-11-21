"""Mission process contracts and live Qt controls."""

import os
import subprocess
import time

import pytest

from labview_ai.robot.mission import (
    MissionError,
    decode,
    demo,
    fields,
    frame,
    from_json,
    to_json,
)

BINARY = os.environ.get("LABVIEW_AI_CPP_MISSION")
worker_only = pytest.mark.skipif(not BINARY, reason="LABVIEW_AI_CPP_MISSION is unset")


def test_scene_round_trip_and_malformed_reply():
    assert from_json(to_json(demo())) == demo()
    with pytest.raises(MissionError):
        from_json('{"schema":"robot-mission-scenario/v1","mode":"REAL"}')
    with pytest.raises(MissionError, match="protocol"):
        decode(b'{"version":1,"id":9,"ok":true,"mode":"SIMULATED"}', 1)


@worker_only
def test_native_worker_rejects_stale_commands():
    data = b"".join(
        (
            frame(1, "CONFIG", fields(demo())),
            frame(2, "START", (0,)),
            frame(3, "STEP", (0, 12)),
            frame(4, "STEP", (0, 1)),
            frame(5, "STATE"),
        )
    )
    r = subprocess.run(
        [BINARY], input=data, capture_output=True, timeout=8, check=True
    ).stdout.splitlines()
    assert decode(r[2], 3).status["tick"] == 12
    with pytest.raises(MissionError, match="Stale"):
        decode(r[3], 4)
    assert decode(r[4], 5).status["phase"] == "STOPPED"


@pytest.fixture
def desktop(monkeypatch, tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QCoreApplication, QEvent, QSettings
    from PySide6.QtWidgets import QApplication

    from labview_ai.ui.mission_panel import MissionPanel

    app = QApplication.instance() or QApplication([])
    settings = QSettings(str(tmp_path / "mission.ini"), QSettings.Format.IniFormat)
    panel = MissionPanel(settings)
    yield app, panel
    panel.shutdown()
    panel.close()
    panel.deleteLater()
    app.processEvents()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def wait(app, predicate, seconds=15):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        if predicate():
            return
        time.sleep(0.003)
    assert predicate()


@worker_only
def test_native_desktop_start_to_release(desktop):
    app, panel = desktop
    panel.start()
    wait(app, lambda: panel.status is not None and panel.status["phase"] == "COMPLETED")
    wait(app, lambda: panel.image.has_image and not panel.worker.pending)
    assert panel.status["held"] == 0 and panel.status["placement_error"] < 0.10
    assert any(row[1] == "VERIFYING_ATTACHMENT" for row in panel.status["events"])
    panel.save_local()
    assert from_json(panel.settings.value(panel.settings_key)) == demo()
    panel.worker.send("REPORT")
    wait(app, lambda: panel.report is not None)
    assert panel.report["trajectory"][-1][3] == 0 and len(panel.report["detections"]) >= 2


@worker_only
@pytest.mark.parametrize("fault", ("exit", "timeout"))
def test_desktop_worker_failure_requires_operator_restart(desktop, fault):
    from PySide6.QtCore import QProcess

    app, panel = desktop
    panel.start()
    wait(app, lambda: panel.status and panel.status["active"])
    panel.pause.setChecked(True)
    wait(app, lambda: not panel.worker.pending)
    worker = panel.worker
    if fault == "exit":
        worker.process.kill()
    else:
        worker.watchdog.setInterval(45)
        worker.process.readyReadStandardOutput.disconnect(worker._read)
        worker.send("STATE")
    wait(app, lambda: panel.status is None)
    assert "worker" in panel.message.text()
    if fault == "timeout":
        assert "timed out" in panel.message.text()
    wait(app, lambda: worker.process.state() == QProcess.ProcessState.NotRunning)
    assert not panel.timer.isActive()
    panel.start()
    wait(app, lambda: panel.status and panel.status["active"])


def test_no_worker_shows_explicit_error(desktop, monkeypatch):
    _, panel = desktop
    monkeypatch.delenv("LABVIEW_AI_CPP_MISSION", raising=False)
    panel.start()
    assert panel.status is None and "LABVIEW_AI_CPP_MISSION" in panel.message.text()
