"""Read-only acquisition contracts and deterministic, offline sensor signals."""

import csv
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from io import StringIO
from math import isfinite, sin, tau
from time import monotonic
from typing import Literal, Protocol

from labview_ai.robot.sensor_profiles import PROFILES

LOGGER = logging.getLogger(__name__)
MIN_RATE = 1
MAX_RATE = 20
TIMEOUT_S = 0.25
Origin = Literal["SIMULATED", "HARDWARE"]


@dataclass(frozen=True)
class Capability:
    status: str
    max_hz: int


class SensorDriver(Protocol):
    """Future adapters must return within the supplied timeout using bounded I/O.

    Capability checks report readiness, a sample rate ceiling, or a state
    such as disconnected or unsupported. Readings use seconds relative to
    the session clock. Use ConnectionError for a lost connection. No configuration,
    deployment, or actuator operation is part of the interface.
    """

    origin: Origin

    def check(self, sensor: str, *, timeout_s: float) -> Capability: ...

    def read(
        self,
        sensor: str,
        elapsed_s: float,
        *,
        timeout_s: float,
    ) -> tuple[float, dict[str, float]]: ...


class DisabledHardware:
    origin: Origin = "HARDWARE"

    def check(self, sensor: str, *, timeout_s: float) -> Capability:
        return Capability("blocked_not_wired", 0)

    def read(self, sensor: str, elapsed_s: float, *, timeout_s: float):
        raise OSError("External sensor access is disabled")


def _encoder(t, period):
    def count(x):
        return round(100 * x + 6 * sin(tau * x / 3))

    return {"counts": count(t), "delta": count(t) - count(max(0, t - period))}


def _imu(t, _period):
    return {
        "accel_x": 0.7 * sin(tau * t / 3),
        "accel_y": 0.4 * sin(tau * t / 4),
        "accel_z": 9.81 + 0.15 * sin(tau * t / 2),
        "gyro_x": 8 * sin(tau * t / 3),
        "gyro_y": 5 * sin(tau * t / 4),
        "gyro_z": 18 * sin(tau * t / 5),
    }


def _ultrasonic(t, _period):
    return {"distance": 75 + 25 * sin(tau * t / 6)}


def _infrared(t, _period):
    return {"signal": 1.45 + 0.65 * sin(tau * t / 5)}


def _camera(t, period):
    return {"frame_placeholder": round(t / period)}


class SimulatedSensors:
    origin: Origin = "SIMULATED"
    signals = {
        "encoder_set": _encoder,
        "imu_navx": _imu,
        "ultrasonic": _ultrasonic,
        "infrared": _infrared,
        "webcam": _camera,
    }

    def __init__(self):
        self._last_elapsed = None

    def check(self, sensor: str, *, timeout_s: float) -> Capability:
        self._last_elapsed = None
        return (
            Capability("ready", MAX_RATE)
            if sensor in self.signals
            else Capability("unsupported", 0)
        )

    def read(self, sensor: str, elapsed_s: float, *, timeout_s: float):
        period = elapsed_s - self._last_elapsed if self._last_elapsed is not None else 1
        self._last_elapsed = elapsed_s
        return elapsed_s, self.signals[sensor](elapsed_s, period)


@dataclass(frozen=True)
class Sample:
    sensor: str
    origin: Origin
    elapsed_s: float
    observed_at_utc: str
    values: dict[str, float]


class SensorSession:
    """Apply capability, rate and freshness checks before exposing readings."""

    def __init__(self, driver: SensorDriver):
        self.driver = driver
        self.status = "idle"
        self.sensor = ""
        self.rate = 0
        self._active = False

    def _status(self, status: str) -> str:
        if status != self.status:
            log = LOGGER.info if status in {"ready", "blocked_not_wired"} else LOGGER.warning
            log("Sensor %s [%s]: %s", self.sensor, self.driver.origin, status)
        self.status = status
        return status

    def start(self, sensor: str, rate: int) -> str:
        self.sensor, self.rate = sensor, rate
        self._active = False
        if sensor not in PROFILES:
            return self._status("unsupported")
        if type(rate) is not int or not MIN_RATE <= rate <= MAX_RATE:
            return self._status("invalid_rate")
        started = monotonic()
        try:
            cap = self.driver.check(sensor, timeout_s=TIMEOUT_S)
        except TimeoutError:
            return self._status("timeout")
        except ConnectionError:
            return self._status("disconnected")
        except OSError:
            return self._status("communication_error")
        if monotonic() - started > TIMEOUT_S:
            return self._status("timeout")
        if not isinstance(cap, Capability) or type(cap.max_hz) is not int:
            return self._status("invalid_data")
        if cap.status != "ready":
            return self._status(cap.status)
        if rate > cap.max_hz:
            return self._status("invalid_rate")
        self._active = True
        self._index = 0
        self._start = monotonic()
        self._next_read = self._start
        self._last_stamp = -1.0
        return self._status("ready")

    def sample(self) -> Sample | None:
        if not self._active:
            return None
        now = monotonic()
        simulated = self.driver.origin == "SIMULATED"
        if not simulated and now < self._next_read:
            return None
        self._next_read = now + 1 / self.rate
        elapsed = self._index / self.rate if simulated else now - self._start
        self._index += 1
        try:
            reading = self.driver.read(self.sensor, elapsed, timeout_s=TIMEOUT_S)
        except TimeoutError:
            self._status("timeout")
            return None
        except ConnectionError:
            self._status("disconnected")
            return None
        except OSError:
            self._status("communication_error")
            return None
        latency = monotonic() - now
        if latency > TIMEOUT_S:
            self._status("timeout")
            return None
        if not isinstance(reading, tuple) or len(reading) != 2:
            self._status("invalid_data")
            return None
        stamp, values = reading
        channels = dict(PROFILES[self.sensor].channels)
        if (
            type(stamp) not in (int, float)
            or not isfinite(stamp)
            or not isinstance(values, dict)
            or values.keys() != channels.keys()
            or any(
                type(value) not in (int, float) or not isfinite(value) for value in values.values()
            )
        ):
            self._status("invalid_data")
            return None
        clock = elapsed if simulated else elapsed + latency
        if stamp > clock + 0.001:
            self._status("invalid_data")
            return None
        if stamp <= self._last_stamp or clock - stamp > max(TIMEOUT_S, 2 / self.rate):
            self._status("stale")
            return None
        self._last_stamp = stamp
        self._status("ready")
        return Sample(
            self.sensor,
            self.driver.origin,
            stamp,
            datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            dict(values),
        )


def csv_recording(samples: list[Sample]) -> str:
    with StringIO(newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            ("origin", "sensor", "observed_at_utc", "elapsed_s", "channel", "value", "unit")
        )
        for sample in samples:
            for channel, unit in PROFILES[sample.sensor].channels:
                writer.writerow(
                    (
                        sample.origin,
                        sample.sensor,
                        sample.observed_at_utc,
                        f"{sample.elapsed_s:.6f}",
                        channel,
                        round(sample.values[channel], 6),
                        unit,
                    )
                )
        return stream.getvalue()
