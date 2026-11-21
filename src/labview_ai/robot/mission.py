"""Authored simulation scenarios and bounded MISSION1 replies."""

import base64
import json
from dataclasses import asdict, astuple, dataclass
from math import isfinite, tau

from labview_ai.robot.navigation import DT, Pose, Rectangle

MAX_FRAME = 196608
MAX_REQUEST = 8192
MAX_FILE = 65536
MAX_TICKS = 3000
COLORS = ("Red", "Green", "Blue")
SCHEMA = "robot-mission-scenario/v1"
TERMINAL = frozenset(("IDLE", "COMPLETED", "FAILED", "STOPPED"))
PHASES = TERMINAL | frozenset(
    "INITIALIZING SEARCHING TARGET_DETECTED TARGET_VALIDATING PLANNING_PICKUP NAVIGATING_TO_PICKUP "
    "ALIGNING VERIFYING_PICKUP OPENING GRASPING VERIFYING_ATTACHMENT LIFTING PLANNING_DELIVERY "
    "NAVIGATING_TO_DELIVERY VERIFYING_PLACEMENT LOWERING RELEASING VERIFYING_RELEASE RECOVERY".split()
)


class MissionError(ValueError):
    pass


@dataclass(frozen=True)
class Ball:
    x: float
    y: float
    radius: float
    mass: float
    color: int


@dataclass(frozen=True)
class Scenario:
    color: int
    width: float
    height: float
    start: Pose
    destination: tuple[float, float]
    tolerance: float
    center_height: float | None
    balls: tuple[Ball, ...]
    obstacles: tuple[Rectangle, ...]


@dataclass(frozen=True)
class Reply:
    status: dict
    rgb: bytes | None


def demo():
    return Scenario(
        0,
        6,
        4,
        Pose(0.90, 0.80, 0),
        (5.2, 1.43),
        0.10,
        0.13,
        (Ball(1.08, 2.03, 0.13, 0.18, 0), Ball(1.65, 1.97, 0.13, 0.18, 2)),
        (Rectangle(2.65, 0, 0.80, 2.45),),
    )


def _num(value, low, high):
    return type(value) in (int, float) and low <= value <= high and isfinite(value)


def _int(value, low, high):
    return type(value) is int and low <= value <= high


def _check_range(ranges):
    return all(_num(*row) for row in ranges)


def validate(s):
    x, y = s.destination
    if not _int(s.color, 0, 2) or not _check_range(
        (
            (s.width, 1, 12),
            (s.height, 1, 12),
            (s.start.x, 0, s.width),
            (s.start.y, 0, s.height),
            (s.start.heading, -tau, tau),
            (x, 0, s.width),
            (y, 0, s.height),
            (s.tolerance, 0.035, 0.35),
        )
    ):
        raise MissionError("Invalid virtual arena, starting pose or delivery zone.")
    if s.center_height is not None and not _num(s.center_height, 0, 1):
        raise MissionError("Center-height assumption must be 0–1 m or missing.")
    if len(s.balls) > 8 or len(s.obstacles) > 20:
        raise MissionError("The mission supports eight balls and twenty obstructions.")
    for ball in s.balls:
        if not _int(ball.color, 0, 2) or not _check_range(
            (
                (ball.x, 0, s.width),
                (ball.y, 0, s.height),
                (ball.radius, 0.01, 0.35),
                (ball.mass, 0.005, 5),
            )
        ):
            raise MissionError("A ball has an invalid color, position, radius or mass.")
    for obstacle in s.obstacles:
        if not _check_range(
            (
                (obstacle.x, 0, s.width),
                (obstacle.y, 0, s.height),
                (obstacle.width, 0.02, s.width - obstacle.x + 1e-9),
                (obstacle.height, 0.02, s.height - obstacle.y + 1e-9),
            )
        ):
            raise MissionError("An obstruction has invalid dimensions or is outside the arena.")


def to_json(s):
    validate(s)
    return json.dumps({"schema": SCHEMA, "mode": "SIMULATED", "scenario": asdict(s)}, indent=2)


def from_json(raw):
    try:
        if not isinstance(raw, (bytes, str)) or len(raw) > MAX_FILE:
            raise ValueError
        doc = json.loads(raw)
        if doc["schema"] != SCHEMA or doc["mode"] != "SIMULATED":
            raise MissionError("Select a version 1 simulated mission scenario.")
        s = doc["scenario"]
        scene = Scenario(
            **{
                **s,
                "start": Pose(**s["start"]),
                "destination": tuple(s["destination"]),
                "balls": tuple(Ball(**ball) for ball in s["balls"]),
                "obstacles": tuple(Rectangle(**box) for box in s["obstacles"]),
            }
        )
        validate(scene)
        return scene
    except MissionError:
        raise
    except (ValueError, TypeError, KeyError, RecursionError) as error:
        raise MissionError("Invalid or oversized mission scenario.") from error


def fields(s):
    validate(s)
    return (
        s.color,
        s.width,
        s.height,
        *astuple(s.start),
        *s.destination,
        s.tolerance,
        -1 if s.center_height is None else s.center_height,
        len(s.balls),
        len(s.obstacles),
        *(v for ball in s.balls for v in astuple(ball)),
        *(v for box in s.obstacles for v in astuple(box)),
    )


def frame(request, command, values=()):
    raw = " ".join(map(str, ("MISSION1", request, command, *values))).encode("ascii")
    if len(raw) > MAX_REQUEST:
        raise MissionError("Mission request exceeds 8 KiB.")
    return raw + b"\n"


def _vec(value, size, low=-24, high=24):
    return isinstance(value, list) and len(value) == size and all(_num(v, low, high) for v in value)


def _message(value):
    return isinstance(value, str) and 0 < len(value) <= 180 and value.isprintable()


def _rows(value, limit):
    if not isinstance(value, list) or len(value) > limit:
        raise ValueError
    if not all(isinstance(row, list) for row in value):
        raise ValueError
    return value


def _image(data, tick):
    w, h = data["width"], data["height"]
    if (
        not _int(w, 80, 240)
        or not _int(h, 60, 160)
        or not _num(data["time_s"], 0, tick * DT + 1e-7)
    ):
        raise ValueError
    raw = data["rgb"]
    if not isinstance(raw, str) or len(raw) != w * h * 4:
        raise ValueError
    rgb = base64.b64decode(raw, validate=True)
    if len(rgb) != w * h * 3:
        raise ValueError
    for x0, y0, x1, y1, u, v, quality in _rows(data["boxes"], 16):
        if not (
            _int(x0, 0, w - 1)
            and _int(x1, x0, w - 1)
            and _int(y0, 0, h - 1)
            and _int(y1, y0, h - 1)
            and _num(u, x0, x1 + 1)
            and _num(v, y0, y1 + 1)
            and _num(quality, 0, 1)
        ):
            raise ValueError
    return rgb


def _evidence(data, tick):
    prior = -1
    for t, truth, odometry, held in _rows(data["trajectory"], 800):
        if (
            not _int(t, prior + 1, tick)
            or not _vec(truth, 3)
            or not _vec(odometry, 3)
            or not _int(held, 0, 8)
        ):
            raise ValueError
        prior = t
    for sequence, t, pixel, location, quality in _rows(data["detections"], 16):
        if not (
            _int(sequence, 1, data["frame_id"])
            and _int(t, 0, tick)
            and _vec(pixel, 2, 0, 240)
            and _vec(location, 2, -40, 40)
            and _num(quality, 0, 1)
        ):
            raise ValueError


def decode(raw, request):
    try:
        if len(raw) > MAX_FRAME:
            raise ValueError
        data = json.loads(raw)
        if not _int(data["version"], 1, 1) or not _int(data["id"], request, request):
            raise ValueError
        if data["ok"] is False and _message(data["error"]):
            raise MissionError(f"Worker protocol rejected request. {data['error']}")
        state = data["phase"]
        tick = data["tick"]
        if not (
            data["ok"] is True
            and data["mode"] == "SIMULATED"
            and state in PHASES
            and type(data["active"]) is bool
            and data["active"] == (state not in TERMINAL)
            and type(data["accepted"]) is bool
            and type(data["stationary"]) is bool
            and _int(tick, 0, MAX_TICKS)
            and _int(data["frame_id"], 0, MAX_TICKS)
            and _int(data["held"], 0, 8)
            and _num(data["lift"], 0, 0.65)
            and _num(data["jaw"], 0.01999, 0.32001)
            and _message(data["reason"])
            and _message(data["arm"])
            and _vec(data["truth"], 3)
            and _vec(data["odometry"], 3)
        ):
            raise ValueError
        if not _vec(data["route_origin"], 2) or not all(
            _vec(point, 2) for point in _rows(data["route"], 82)
        ):
            raise ValueError
        ids = set()
        for oid, x, y, z in _rows(data["objects"], 8):
            if (
                not _int(oid, 1, 8)
                or oid in ids
                or not _check_range(((x, -24, 24), (y, -24, 24), (z, 0, 3)))
            ):
                raise ValueError
            ids.add(oid)
        if data["held"] and data["held"] not in ids:
            raise ValueError
        previous = 0
        for when, label, reason in _rows(data["events"], 100):
            if not _int(when, previous, tick) or label not in PHASES or not _message(reason):
                raise ValueError
            previous = when
        if not data["events"] or data["events"][-1][1:] != [state, data["reason"]]:
            raise ValueError
        target = data["target"]
        if target is not None and not (
            _int(target["tick"], 0, tick)
            and _num(target["quality"], 0, 1)
            and _vec(target["map"], 2, -40, 40)
        ):
            raise ValueError
        error = data["placement_error"]
        if (error is not None and not _num(error, 0, 24)) or (
            state == "COMPLETED" and (error is None or data["held"] != 0)
        ):
            raise ValueError
        rgb = _image(data["image"], tick) if "image" in data else None
        if "trajectory" in data or "detections" in data:
            _evidence(data, tick)
        return Reply(data, rgb)
    except MissionError:
        raise
    except (ValueError, KeyError, TypeError, RecursionError) as error:
        raise MissionError("Invalid simulated mission protocol reply.") from error
