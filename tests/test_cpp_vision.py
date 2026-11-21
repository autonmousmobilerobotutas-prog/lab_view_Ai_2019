"""Native-worker and Qt tests for the simulated perception pipeline."""

import json
import os
import subprocess
import time
from dataclasses import replace
from pathlib import Path

import pytest

from labview_ai.robot.navigation import Pose, Simulation, demo_scenario
from labview_ai.robot.vision import (
    DEMO_OCCLUDER,
    Capture,
    VisionError,
    decode_frame,
    demo_vision,
    request_frame,
    scenario_from_json,
    scenario_to_json,
)

BINARY = os.environ.get("LABVIEW_AI_CPP_VISION")
requires_worker = pytest.mark.skipif(not BINARY, reason="LABVIEW_AI_CPP_VISION is unset")


def capture_request(scenario=None, *, pose=Pose(0.7, 0.75), frame_id=1):
    return Capture(frame_id, 0, pose, pose, scenario or demo_vision(), ())


def run_worker(capture):
    result = subprocess.run(
        [BINARY], input=request_frame(capture), capture_output=True, check=True, timeout=5
    )
    return decode_frame(result.stdout, capture)


def test_save_reload_and_invalid_trim():
    example = demo_vision()
    assert scenario_from_json(scenario_to_json(example)) == example
    document = json.loads(scenario_to_json(example))
    document["scenario"]["camera"]["width"] = 481
    with pytest.raises(VisionError):
        scenario_from_json(json.dumps(document))
    assert b"VISION1" in request_frame(capture_request())


@requires_worker
def test_worker_visible_occlusion_motion_and_bearing_only():
    initial = capture_request()
    result = run_worker(initial)
    assert result.metadata["mode"] == "SIMULATED"
    detections = result.metadata["detections"]
    assert len(detections) == 2
    for detection in detections:
        gt = min(
            result.metadata["ground_truth"],
            key=lambda p: abs(p["world_m"][0] - detection["world_m"][0]),
        )
        assert detection["pixel"] == pytest.approx(gt["projected_center"], abs=2)
        assert detection["world_m"] == pytest.approx(gt["world_m"], abs=0.09)
    covered = replace(initial.scenario, blocks=(DEMO_OCCLUDER,))
    assert run_worker(capture_request(covered)).metadata["status"] == "NO_DETECTION"
    bearing_only = replace(initial.scenario, center_height_m=None)
    assert all(
        d["world_m"] is None
        for d in run_worker(capture_request(bearing_only)).metadata["detections"]
    )
    moved = run_worker(capture_request(pose=Pose(0.85, 0.75), frame_id=2))

    def bearing(frame):
        return min(d["bearing_rad"] for d in frame.metadata["detections"])

    assert bearing(moved) < bearing(result)
    assert moved.rgb != result.rgb


@requires_worker
def test_worker_rejects_bad_request_and_truncated_frames():
    request = capture_request()
    raw = subprocess.run(
        [BINARY], input=b"VISION2 1 invalid\n", capture_output=True, check=True, timeout=5
    ).stdout
    with pytest.raises(VisionError, match="version"):
        decode_frame(raw, request)
    frame = subprocess.run(
        [BINARY], input=request_frame(request), capture_output=True, check=True, timeout=5
    ).stdout
    with pytest.raises(VisionError, match="RGB"):
        decode_frame(frame[:-1], request)
    with pytest.raises(VisionError, match="RGB"):
        decode_frame(frame + b"x", request)


@pytest.fixture
def ui(monkeypatch, tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QCoreApplication, QEvent, QSettings
    from PySide6.QtWidgets import QApplication

    from labview_ai.ui.vision_panel import VisionPanel

    app = QApplication.instance() or QApplication([])
    sim = Simulation(demo_scenario())
    settings = QSettings(str(tmp_path / "vision.ini"), QSettings.Format.IniFormat)
    panel = VisionPanel(settings, lambda: sim)
    yield app, panel, sim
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
def test_qt_preview_and_scenario_persistence(ui):
    app, panel, sim = ui
    preview = []
    panel.preview_requested.connect(preview.append)
    panel.capture()
    wait_for(app, lambda: panel.result is not None)
    assert panel.image.has_image and panel.detections.count() == 2
    panel.detections.setCurrentIndex(1)
    panel.preview_button.click()
    assert preview and len(preview[0]) == 2
    assert not sim.route and sim.ticks == 0
    panel.save_local()
    assert scenario_from_json(panel.settings.value(panel.settings_key)) == demo_vision()


@requires_worker
@pytest.mark.parametrize("failure", ("timeout", "exit"))
def test_qt_error_and_next_frame_recover(ui, failure):
    from PySide6.QtCore import QProcess

    app, panel, _ = ui
    process = panel.worker.process
    if failure == "timeout":
        process.started.disconnect(panel.worker._send)
        panel.worker.watchdog.setInterval(40)
    panel.capture()
    if failure == "exit":
        process.kill()
    wait_for(app, lambda: not panel.worker.pending and panel.result is None)
    assert ("timed out" if failure == "timeout" else "worker") in panel.status.text()
    wait_for(app, lambda: process.state() == QProcess.ProcessState.NotRunning)
    if failure == "timeout":
        process.started.connect(panel.worker._send)
        panel.worker.watchdog.setInterval(3000)
    panel.capture()
    wait_for(app, lambda: panel.result is not None)


def test_qt_missing_worker(ui, monkeypatch):
    _, panel, _ = ui
    monkeypatch.setenv("LABVIEW_AI_CPP_VISION", str(Path("/missing/robot_cpp_vision")))
    panel.capture()
    assert "LABVIEW_AI_CPP_VISION" in panel.status.text()
    assert panel.result is None
