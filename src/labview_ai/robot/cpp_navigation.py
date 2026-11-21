"""Wire format for the offline C++ worker. Scenario JSON stays in Python."""

import json
from dataclasses import astuple, dataclass
from math import isfinite

from labview_ai.robot.navigation import NavigationError, Pose

MAX_FRAME = 65536
DEFAULT_ACCELERATION = 80
STATES = frozenset(
    (
        "Ready",
        "Manual step",
        "Following",
        "Route blocked",
        "Waypoints reached",
        "Collision stop",
        "Tracking timeout",
        "Stopped",
        "Fault",
    )
)


@dataclass(frozen=True)
class CppSnapshot:
    state: str
    ticks: int
    arrived: int
    condition: float
    truth: Pose
    odometry: Pose
    counts: tuple[int, ...]
    rates: tuple[float, ...]


def config_fields(scenario, acceleration=DEFAULT_ACCELERATION):
    return (
        scenario.width_m,
        scenario.height_m,
        scenario.footprint_m,
        *astuple(scenario.start),
        scenario.speed_mps,
        scenario.max_wheel_rad_s,
        acceleration,
        scenario.encoder_bias_pct,
        *(field for wheel in scenario.wheels for field in astuple(wheel)[1:]),
        len(scenario.obstacles),
        *(field for box in scenario.obstacles for field in astuple(box)),
    )


def route_fields(route, stops):
    markers = frozenset(stops)
    return (len(route), *(v for i, point in enumerate(route) for v in (*point, int(i in markers))))


def frame(request_id, command, fields=()):
    raw = " ".join(map(str, ("V1", request_id, command, *fields))).encode("ascii")
    if len(raw) > MAX_FRAME:
        raise NavigationError("C++ request exceeds the protocol limit.")
    return raw + b"\n"


def _integer(value, low, high):
    return type(value) is int and low <= value <= high


def _number(value, low, high):
    return type(value) in (int, float) and low <= value <= high and isfinite(value)


def _vector(data, name, size, predicate):
    values = data[name]
    if not isinstance(values, list) or len(values) != size or not all(map(predicate, values)):
        raise ValueError
    return values


def snapshot(raw, request_id):
    """Validate an entire response before mutating the desktop's view state."""
    try:
        if len(raw) > MAX_FRAME:
            raise ValueError
        data = json.loads(raw)
        if not _integer(data["version"], 1, 1) or not _integer(data["id"], request_id, request_id):
            raise ValueError
        if data["ok"] is False:
            error = data["error"]
            if isinstance(error, str) and 0 < len(error) <= 160 and error.isprintable():
                raise NavigationError(error)
            raise ValueError
        if data["ok"] is not True or data["mode"] != "SIMULATED" or data["state"] not in STATES:
            raise ValueError
        if (
            not _integer(data["rank"], 3, 3)
            or not _integer(data["ticks"], 0, 1_000_000_000)
            or not _integer(data["arrived"], 0, 20)
            or not _number(data["condition"], 1, 1e5)
        ):
            raise ValueError
        return CppSnapshot(
            data["state"],
            data["ticks"],
            data["arrived"],
            data["condition"],
            Pose(*_vector(data, "truth", 3, lambda v: _number(v, -12, 12))),
            Pose(*_vector(data, "odometry", 3, lambda v: _number(v, -1e11, 1e11))),
            tuple(_vector(data, "counts", 4, lambda v: _integer(v, -(2**63), 2**63 - 1))),
            tuple(_vector(data, "rates", 4, lambda v: _number(v, -40.00000001, 40.00000001))),
        )
    except NavigationError:
        raise
    except (ValueError, KeyError, TypeError, RecursionError) as error:
        raise NavigationError("C++ worker returned an invalid protocol response.") from error
