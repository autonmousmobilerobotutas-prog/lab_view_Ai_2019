"""Offline native C++ worker and Qt workspace checks."""

import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import pytest

from labview_ai.robot.manipulation import (
    ManipulationError,
    Snapshot,
    config_fields,
    decode,
    demo,
    frame,
    from_json,
    to_json,
)
from labview_ai.robot.navigation import Pose

WORKER = os.environ.get("LABVIEW_AI_CPP_MANIPULATION")
requires_worker = pytest.mark.skipif(not WORKER, reason="LABVIEW_AI_CPP_MANIPULATION is unset")
POSE = Pose(0.7, 0.75, 0)


def test_virtual_scenario_round_trip():
    scenario = demo()
    assert from_json(to_json(scenario)) == scenario
    assert to_json(scenario) != to_json(demo(far=True))
    with pytest.raises(ManipulationError):
        to_json(replace(scenario, open_max=0.01))


class Worker:
    def __init__(self, scenario):
        self.process = subprocess.Popen([WORKER], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.reader = ThreadPoolExecutor(max_workers=1)
        self.seq = 0
        try:
            self.snapshot = self.request("CONFIG", *config_fields(scenario, POSE, ()))
        except BaseException:
            self.__exit__()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.process.stdin.close()
        try:
            self.process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=3)
        self.reader.shutdown()
        self.process.stdout.close()

    def request(self, request, *args):
        self.seq += 1
        self.process.stdin.write(frame(self.seq, request, args))
        self.process.stdin.flush()
        try:
            line = self.reader.submit(self.process.stdout.readline, 8193).result(timeout=5)
        except TimeoutError:
            self.process.kill()
            pytest.fail("native manipulation worker did not reply")
        self.snapshot = decode(line, self.seq)
        return self.snapshot

    def action(self, name, *args):
        return self.request(name, self.snapshot.tick * 0.05, *args)

    def finish(self, pose=POSE):
        for _ in range(450):
            if not self.snapshot.busy:
                return self.snapshot
            self.request("STEP", pose.x, pose.y, pose.heading, 1)
        pytest.fail("manipulation did not finish")


@requires_worker
def test_native_worker_pick_carry_stop_release():
    with Worker(demo()) as worker:
        assert worker.action("INIT").accepted
        assert worker.action("HOME").busy
        assert worker.finish().lower
        assert worker.action("OPEN").busy
        assert worker.finish().opening == pytest.approx(0.32)
        assert worker.action("GRASP", 1).held == 0
        assert worker.finish().held == 1
        assert worker.action("CARRY", 0.4).accepted
        carried = worker.finish()
        assert carried.state == "CARRY_READY" and carried.objects[0][1][2] > 0.4
        shifted = worker.request("STEP", 0.9, 0.75, 0, 0)
        assert shifted.objects[0][1][0] == pytest.approx(0.9)
        assert worker.request("STOP").held == 1
        assert worker.action("RESET").held == 1
        worker.request("STEP", 0.9, 0.75, 0, 1)
        assert worker.action("RELEASE").busy
        released = worker.finish(Pose(0.9, 0.75, 0))
        assert released.state == "RELEASED" and released.held == 0
        assert released.objects[0][1] == pytest.approx((0.9, 1.23, 0.13))


@requires_worker
def test_grasp_failure_protocol_errors_and_limits():
    with Worker(demo(far=True)) as worker:
        assert worker.action("INIT").accepted
        assert not worker.action("MOVE", 9).accepted
        assert worker.action("GRASP", 1).state == "FAULT"
        assert not worker.snapshot.held and "reach" in worker.snapshot.reason
        assert worker.action("RESET").accepted
        assert worker.action("INJECT", 1).accepted
        assert worker.action("HOME").accepted
        assert worker.finish().state == "FAULT"
        assert not worker.snapshot.lower and "end-stop" in worker.snapshot.reason
        with pytest.raises(ManipulationError, match="protocol"):
            worker.request("STATE", "extra")
    raw = subprocess.run(
        [WORKER], input=b"MANIP0 1 STATE\n", capture_output=True, timeout=5, check=True
    )
    with pytest.raises(ManipulationError, match="protocol"):
        decode(raw.stdout, 1)


def test_malformed_reply_is_rejected():
    with pytest.raises(ManipulationError, match="protocol"):
        decode(b'{"version":1,"id":1,"mode":"REAL"}', 1)


@pytest.fixture
def desktop(monkeypatch, tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QCoreApplication, QEvent, QSettings
    from PySide6.QtWidgets import QApplication

    from labview_ai.ui.manipulation_panel import ManipulationPanel

    app = QApplication.instance() or QApplication([])
    settings = QSettings(str(tmp_path / "manip.ini"), QSettings.Format.IniFormat)
    panel = ManipulationPanel(settings, lambda: (POSE, True, ()), lambda: None)
    yield app, panel
    panel.stop()
    panel.close()
    panel.deleteLater()
    app.processEvents()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def wait_for(app, predicate):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        app.processEvents()
        if predicate():
            return
        time.sleep(0.005)
    assert predicate()


@requires_worker
@pytest.mark.parametrize("failure", ("exit", "timeout"))
def test_desktop_step_save_and_worker_recovery(desktop, failure):
    from PySide6.QtCore import QProcess

    app, panel = desktop
    panel.initialize()
    wait_for(app, lambda: panel.snapshot is not None and panel.snapshot.state == "READY")
    assert isinstance(panel.snapshot, Snapshot)
    panel.pause_button.setChecked(True)
    panel.action("HOME")
    wait_for(app, lambda: panel.snapshot.state == "HOMING")
    assert panel.snapshot.tick == 0
    panel.step()
    wait_for(app, lambda: panel.snapshot.tick == 1)
    assert panel.snapshot.lift < 0.30
    panel.save_local()
    assert from_json(panel.settings.value(panel.settings_key)) == demo()
    worker = panel.worker
    if failure == "exit":
        worker.process.kill()
    else:
        worker.watchdog.setInterval(40)
        worker.process.readyReadStandardOutput.disconnect(worker._read)
        panel.step()
    wait_for(app, lambda: panel.snapshot is None)
    if failure == "timeout":
        assert "timed out" in panel.message.text()
    assert not panel.buttons["GRASP"].isEnabled()
    wait_for(app, lambda: worker.process.state() == QProcess.ProcessState.NotRunning)
    panel.initialize()
    wait_for(app, lambda: panel.snapshot is not None and panel.snapshot.state == "READY")


def test_missing_worker_never_falls_back(desktop, monkeypatch):
    _, panel = desktop
    monkeypatch.setenv("LABVIEW_AI_CPP_MANIPULATION", str(Path("/missing/robot_cpp_manipulation")))
    panel.initialize()
    assert "LABVIEW_AI_CPP_MANIPULATION" in panel.message.text()
    assert panel.snapshot is None
