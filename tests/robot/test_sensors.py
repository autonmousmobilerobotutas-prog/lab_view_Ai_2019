import csv
from io import StringIO

import pytest

from labview_ai.robot import sensors
from labview_ai.robot.sensor_profiles import PROFILES, SensorConfig, wiring_review
from labview_ai.robot.sensors import (
    Capability,
    DisabledHardware,
    SensorSession,
    SimulatedSensors,
    csv_recording,
)


@pytest.mark.parametrize("key", ["encoder_set", "imu_navx", "ultrasonic", "infrared", "webcam"])
def test_simulation_is_repeatable_and_never_hardware_evidence(key):
    one = SensorSession(SimulatedSensors())
    two = SensorSession(SimulatedSensors())
    assert one.start(key, 5) == two.start(key, 5) == "ready"
    first = one.sample()
    second = one.sample()
    assert first.values == two.sample().values
    assert first.values != second.values
    assert first.origin == second.origin == "SIMULATED"
    assert first.values.keys() == dict(PROFILES[key].channels).keys()
    data = list(csv.DictReader(StringIO(csv_recording([first, second]))))
    assert len(data) == 2 * len(PROFILES[key].channels)
    assert {row["origin"] for row in data} == {"SIMULATED"}
    assert all(row["unit"] and row["observed_at_utc"] for row in data)


def test_disabled_hardware_and_rate_limits_never_sample():
    session = SensorSession(DisabledHardware())
    assert session.start("encoder_set", 30) == "invalid_rate"
    assert session.start("encoder_set", 5) == "blocked_not_wired"
    assert session.sample() is None


@pytest.mark.parametrize(
    ("behavior", "expected"),
    [
        ("timeout", "timeout"),
        ("error", "communication_error"),
        ("disconnected", "disconnected"),
        ("bad", "invalid_data"),
        ("old", "stale"),
    ],
)
def test_read_contract_rejects_faults_and_logs_status(behavior, expected, caplog):
    class TestDriver:
        origin = "SIMULATED"

        def check(self, sensor, *, timeout_s):
            assert timeout_s > 0
            return Capability("ready", 5)

        def read(self, sensor, elapsed_s, *, timeout_s):
            assert timeout_s > 0
            if behavior == "timeout":
                raise TimeoutError
            if behavior == "error":
                raise OSError
            if behavior == "disconnected":
                raise ConnectionError
            if behavior == "bad":
                return elapsed_s, {"counts": float("nan"), "delta": 0}
            return elapsed_s - 5, {"counts": 1, "delta": 1}

    session = SensorSession(TestDriver())
    assert session.start("encoder_set", 5) == "ready"
    assert session.sample() is None
    assert session.status == expected
    assert expected in caplog.text


def test_unidentified_sensor_and_mxp_ai0_reservations_are_visible():
    config = SensorConfig(route="MXP A · AI0")
    findings = wiring_review("infrared", config, {"MXP A/AI0": "MD2 M0 current sense"}, {})
    assert any("model" in finding.lower() for finding in findings)
    assert any(
        "conflict" in finding.lower() and "M0 current sense" in finding for finding in findings
    )
    other = wiring_review("infrared", config, {"MXP B/AI0": "MD2 M0 current sense"}, {})
    assert not any("conflict:" in finding.lower() for finding in other)


def test_future_adapter_honors_declared_rate_and_cannot_repeat_a_stale_read(monkeypatch):
    clock = [12.0]
    monkeypatch.setattr(sensors, "monotonic", lambda: clock[0])

    class FutureAdapter:
        origin = "HARDWARE"
        calls = 0

        def check(self, sensor, *, timeout_s):
            return Capability("ready", 2)

        def read(self, sensor, elapsed_s, *, timeout_s):
            self.calls += 1
            return 0, {"distance": 20}

    driver = FutureAdapter()
    session = SensorSession(driver)
    assert session.start("ultrasonic", 3) == "invalid_rate"
    assert session.start("ultrasonic", 2) == "ready"
    assert session.sample().origin == "HARDWARE"
    assert session.sample() is None and driver.calls == 1
    clock[0] += 0.5
    assert session.sample() is None and session.status == "stale"
