"""Parity and native desktop integration for the offline C++ process."""

import json
import os
import subprocess
import time
from dataclasses import astuple, replace

import pytest

from labview_ai.robot.cpp_navigation import config_fields, frame, route_fields, snapshot
from labview_ai.robot.navigation import NavigationError, Simulation, demo_scenario

BINARY = os.environ.get("LABVIEW_AI_CPP_SIM")
needs_binary = pytest.mark.skipif(not BINARY, reason="LABVIEW_AI_CPP_SIM is unset")


def exchange(requests):
    data = b"".join(frame(i, command, fields) for i, (command, fields) in enumerate(requests, 1))
    process = subprocess.run([BINARY], input=data, capture_output=True, check=True, timeout=20)
    return process.stdout.splitlines()


@needs_binary
@pytest.mark.parametrize("bias", (0, 2.5))
def test_parity(bias):
    scenario = replace(demo_scenario(), encoder_bias_pct=bias)
    cases = [(0, 0.25, 0), (0.4, 0, 0), (0, 0, 0.7), (-0.3, 0.2, -0.8), (1.5, 1.6, 0.4)] * 10
    outputs = exchange([("CONFIG", config_fields(scenario, 0)), *[("STEP", t) for t in cases]])
    python = Simulation(scenario)
    assert len(outputs) == len(cases) + 1
    for sequence, (twist, output) in enumerate(zip(cases, outputs[1:], strict=True), 2):
        assert python.advance(twist)
        cpp = snapshot(output, sequence)
        assert cpp.ticks == python.ticks
        assert cpp.counts == python.counts
        assert cpp.rates == pytest.approx(python.rates, abs=1e-10)
        assert astuple(cpp.truth) == pytest.approx(astuple(python.truth), abs=1e-10)
        assert astuple(cpp.odometry) == pytest.approx(astuple(python.odometry), abs=1e-10)


@needs_binary
def test_demo_route_and_stop():
    scenario = demo_scenario()
    python = Simulation(scenario)
    python.begin_route()
    commands = [
        ("CONFIG", config_fields(scenario, 0)),
        ("ROUTE", route_fields(python.route, python.stops)),
        *[("FOLLOW", ())] * 370,
        ("STOP", ()),
    ]
    output = exchange(commands)
    completed = snapshot(output[-2], len(output) - 1)
    while python.state == "Following":
        python.follow_step()
    assert completed.state == "Waypoints reached"
    assert completed.arrived == 2 and completed.ticks == python.ticks == 334
    assert completed.counts == python.counts
    assert astuple(completed.truth) == pytest.approx(astuple(python.truth), abs=1e-10)
    stopped = snapshot(output[-1], len(output))
    assert stopped.state == "Stopped" and stopped.rates == (0, 0, 0, 0)


@needs_binary
def test_protocol_errors_and_recovery():
    valid = frame(3, "CONFIG", config_fields(demo_scenario()))
    commands = (
        b"V2 1 HELLO\nV1 2 FOLLOW\n" + valid + b"V1 4 STEP nan 0 0\n"
        b"V1 5 FOLLOW unexpected\nV1 6 ROUTE 1 1 1 3\nV1 7 HELLO\n"
        + b"V1 8 HELLO "
        + b" " * 65536
        + b"\nV1 9 HELLO\n"
    )
    worker = subprocess.run([BINARY], input=commands, capture_output=True, check=True, timeout=10)
    rows = [json.loads(line) for line in worker.stdout.splitlines()]
    assert [row["id"] for row in rows] == list(range(1, 10))
    assert [row["ok"] for row in rows] == [
        False,
        False,
        True,
        False,
        False,
        False,
        True,
        False,
        True,
    ]
    assert rows[-1]["state"] == "Stopped"


def test_invalid_snapshot_rejected():
    with pytest.raises(NavigationError, match="invalid protocol"):
        snapshot(b'{"version":true,"id":1}', 1)


@pytest.fixture
def desktop(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QCoreApplication, QEvent, QThreadPool
    from PySide6.QtWidgets import QApplication

    from labview_ai.ui.navigation_panel import NavigationPanel

    app = QApplication.instance() or QApplication([])
    pool = QThreadPool()
    panel = NavigationPanel(None, pool, dict, dict)
    yield app, panel
    panel.stop()
    panel.close()
    pool.waitForDone()
    panel.deleteLater()
    app.processEvents()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def wait_for(app, predicate, timeout=5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if predicate():
            return
        time.sleep(0.005)
    assert predicate()


@needs_binary
def test_desktop_cpp_execution_and_crash(desktop):
    app, panel = desktop
    panel.show()
    panel.backend.setCurrentIndex(1)
    wait_for(app, lambda: panel.manual_button.isEnabled())
    panel.manual[1].setValue(0.5)
    panel.manual_button.click()
    wait_for(app, lambda: panel.sim.ticks == 1)
    assert panel.sim.truth.y > panel.sim.scenario.start.y
    assert "C++" in panel.backend_state.text() and "rad/s" in panel.encoders.text()
    panel.run_button.click()
    wait_for(app, lambda: panel.sim.state == "Following")
    wait_for(app, lambda: panel.sim.ticks >= 3)
    panel._pause()
    wait_for(app, lambda: not panel._worker.pending)
    paused_ticks = panel.sim.ticks
    app.processEvents()
    assert panel.sim.ticks == paused_ticks
    panel._worker.process.kill()
    wait_for(app, lambda: bool(panel._worker_error))
    assert not panel.timer.isActive() and not panel.manual_button.isEnabled()
    assert panel.backend.currentIndex() == 1 and panel.sim.ticks == paused_ticks
    panel.backend.setCurrentIndex(0)
    assert panel.manual_button.isEnabled() and "Python" in panel.backend_state.text()


def test_desktop_missing_executable(desktop, monkeypatch):
    _, panel = desktop
    monkeypatch.delenv("LABVIEW_AI_CPP_SIM", raising=False)
    panel.backend.setCurrentIndex(1)
    assert "LABVIEW_AI_CPP_SIM" in panel.status.text()
    assert not panel.manual_button.isEnabled() and panel.sim.ticks == 0


@needs_binary
def test_desktop_watchdog_stops_unanswered_request(desktop):
    from PySide6.QtCore import QProcess

    app, panel = desktop
    panel.backend.setCurrentIndex(1)
    wait_for(app, lambda: panel.manual_button.isEnabled())
    worker = panel._worker
    worker.watchdog.setInterval(50)
    # Drop the simulated reply while keeping process-exit signals connected.
    worker.process.readyReadStandardOutput.disconnect(worker._read)
    try:
        panel.manual_button.click()
        wait_for(app, lambda: "timed out" in panel.status.text())
        assert panel.backend.currentIndex() == 1 and panel.sim.ticks == 0
        assert not panel.timer.isActive() and not panel.manual_button.isEnabled()
    finally:
        wait_for(app, lambda: worker.process.state() == QProcess.ProcessState.NotRunning)
