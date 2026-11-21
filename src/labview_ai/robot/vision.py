"""Virtual scene persistence and bounded VISION1 worker frames."""

import json
from dataclasses import asdict, astuple, dataclass
from math import isfinite, pi

from labview_ai.robot.navigation import Pose

SCHEMA = "robot-vision-scenario/v1"
COLORS = ("Red", "Green", "Blue")
MAX_JSON = 65536
MAX_HEADER = 16384
MAX_RGB = 480 * 360 * 3
MAX_OBJECTS = 32


class VisionError(ValueError):
    pass


@dataclass(frozen=True)
class Camera:
    width: int = 320
    height: int = 200
    horizontal_fov_deg: float = 70
    right_m: float = 0
    forward_m: float = 0.10
    height_m: float = 0.45
    yaw_deg: float = 0
    pitch_down_deg: float = 12


@dataclass(frozen=True)
class Ball:
    x: float
    y: float
    radius: float
    color: int = 0


@dataclass(frozen=True)
class Block:
    x: float
    y: float
    width: float
    depth: float
    height: float


DEMO_OCCLUDER = Block(0.49, 1.35, 0.55, 0.25, 0.62)


@dataclass(frozen=True)
class Detector:
    color: int = 0
    min_area: int = 30
    min_fill: float = 0.43
    min_aspect: float = 0.38
    min_chroma: int = 40


@dataclass(frozen=True)
class VisionScenario:
    camera: Camera
    detector: Detector
    balls: tuple[Ball, ...]
    blocks: tuple[Block, ...]
    light: float = 1
    noise: int = 0
    seed: int = 17
    center_height_m: float | None = 0.13
    navigation_obstacles: bool = True


@dataclass(frozen=True)
class Capture:
    frame_id: int
    time_s: float
    truth: Pose
    odometry: Pose
    scenario: VisionScenario
    navigation_blocks: tuple[Block, ...]


@dataclass(frozen=True)
class VisionResult:
    capture: Capture
    metadata: dict
    rgb: bytes


def demo_vision():
    return VisionScenario(
        Camera(),
        Detector(),
        (Ball(0.38, 2.63, 0.13), Ball(1.19, 2.96, 0.13)),
        (Block(1.50, 1.95, 0.36, 0.40, 0.70),),
    )


def _number(value, low, high):
    return type(value) in (float, int) and low <= value <= high and isfinite(value)


def _int(value, low, high):
    return type(value) is int and low <= value <= high


def _validate(scenario, extra_blocks=()):
    c, d = scenario.camera, scenario.detector
    if not (
        _int(c.width, 80, 480)
        and _int(c.height, 60, 360)
        and _number(c.horizontal_fov_deg, 35, 110)
        and _number(c.right_m, -1, 1)
        and _number(c.forward_m, -1, 1)
        and _number(c.height_m, 0.08, 3)
        and _number(c.yaw_deg, -180, 180)
        and _number(c.pitch_down_deg, -35, 70)
    ):
        raise VisionError("Camera dimensions or calibration are outside simulation limits.")
    if not (
        _int(d.color, 0, 2)
        and _int(d.min_area, 5, 10000)
        and _number(d.min_fill, 0.15, 0.95)
        and _number(d.min_aspect, 0.1, 1)
        and _int(d.min_chroma, 15, 180)
    ):
        raise VisionError("Detector thresholds are outside simulation limits.")
    if not (
        _number(scenario.light, 0.25, 1.5)
        and _int(scenario.noise, 0, 40)
        and _int(scenario.seed, 0, 2**31 - 1)
        and (scenario.center_height_m is None or _number(scenario.center_height_m, 0, 3))
        and type(scenario.navigation_obstacles) is bool
    ):
        raise VisionError("Lighting, seed, or target-height assumption is invalid.")
    blocks = (*scenario.blocks, *extra_blocks)
    if len(scenario.balls) + len(blocks) > MAX_OBJECTS:
        raise VisionError("Use up to 32 balls and obstructions including navigation obstacles.")
    for b in scenario.balls:
        if not (
            _number(b.x, -24, 24)
            and _number(b.y, -24, 24)
            and _number(b.radius, 0.01, 0.75)
            and _int(b.color, 0, 2)
        ):
            raise VisionError("A ball has an invalid position, radius or color.")
    for b in blocks:
        if not (
            _number(b.x, -24, 24)
            and _number(b.y, -24, 24)
            and _number(b.width, 0.02, 12)
            and _number(b.depth, 0.02, 12)
            and _number(b.height, 0.02, 3)
        ):
            raise VisionError("A visual obstruction has invalid dimensions or position.")


def scenario_to_json(scenario):
    _validate(scenario)
    return json.dumps(
        {"schema": SCHEMA, "mode": "SIMULATED", "scenario": asdict(scenario)}, indent=2
    )


def scenario_from_json(raw):
    try:
        if not isinstance(raw, (str, bytes)) or len(raw) > MAX_JSON:
            raise VisionError("Vision scenario exceeds 64 KiB or is unreadable.")
        doc = json.loads(raw)
        if doc["schema"] != SCHEMA or doc["mode"] != "SIMULATED":
            raise VisionError("Open a simulated vision scenario.")
        data = doc["scenario"]
        scenario = VisionScenario(
            **{
                **data,
                "camera": Camera(**data["camera"]),
                "detector": Detector(**data["detector"]),
                "balls": tuple(Ball(**b) for b in data["balls"]),
                "blocks": tuple(Block(**b) for b in data["blocks"]),
            }
        )
        _validate(scenario)
        return scenario
    except VisionError:
        raise
    except (KeyError, TypeError, ValueError, RecursionError) as error:
        raise VisionError("Vision scenario has invalid values or fields.") from error


def request_frame(capture):
    s = capture.scenario
    extra = capture.navigation_blocks if s.navigation_obstacles else ()
    _validate(s, extra)
    if not _int(capture.frame_id, 1, 2**31 - 1) or not _number(capture.time_s, 0, 1e9):
        raise VisionError("Invalid simulated frame ID or timestamp.")
    for pose in (capture.truth, capture.odometry):
        if not (
            _number(pose.x, -24, 24)
            and _number(pose.y, -24, 24)
            and _number(pose.heading, -2 * pi, 2 * pi)
        ):
            raise VisionError("Virtual navigation pose is outside vision limits.")
    blocks = (*s.blocks, *extra)
    fields = (
        "VISION1",
        capture.frame_id,
        capture.time_s,
        *astuple(capture.truth),
        *astuple(capture.odometry),
        *astuple(s.camera),
        s.light,
        s.noise,
        s.seed,
        *astuple(s.detector),
        -1 if s.center_height_m is None else s.center_height_m,
        len(s.balls),
        len(blocks),
        *(value for ball in s.balls for value in astuple(ball)),
        *(value for block in blocks for value in astuple(block)),
    )
    encoded = " ".join(map(str, fields)).encode("ascii")
    if len(encoded) > 8192:
        raise VisionError("Vision request exceeds 8 KiB.")
    return encoded + b"\n"


def _vector(value, size, valid):
    return isinstance(value, list) and len(value) == size and all(map(valid, value))


def _detection(row, w, h):
    u, v = row["pixel"]
    x0, y0, x1, y1 = row["box"]
    if not (
        _int(x0, 0, w - 1)
        and _int(x1, x0, w - 1)
        and _int(y0, 0, h - 1)
        and _int(y1, y0, h - 1)
        and _number(u, x0, x1 + 1)
        and _number(v, y0, y1 + 1)
        and _int(row["area"], 1, (x1 - x0 + 1) * (y1 - y0 + 1))
        and _number(row["quality"], 0, 1)
        and type(row["clipped"]) is bool
        and _number(row["bearing_rad"], -pi, pi)
    ):
        return False
    metric = (row["body_m"], row["world_m"], row["sensitivity_m"])
    if metric == (None, None, None):
        return True
    body, world, sensitivity = metric
    return (
        not row["clipped"]
        and _number(sensitivity, 0, 40)
        and all(_vector(xy, 2, lambda n: _number(n, -50, 50)) for xy in (body, world))
    )


def decode_frame(packet, capture):
    header, newline, rgb = packet.partition(b"\n")
    if not newline or len(header) > MAX_HEADER:
        raise VisionError("Vision worker returned an invalid header.")
    try:
        data = json.loads(header)
        if not _int(data["version"], 1, 1) or not _int(
            data["id"], capture.frame_id, capture.frame_id
        ):
            raise ValueError
        if data["ok"] is False:
            message = data["error"]
            if (
                isinstance(message, str)
                and 0 < len(message) <= 180
                and message.isprintable()
                and not rgb
            ):
                raise VisionError(message)
            raise ValueError
        w, h = capture.scenario.camera.width, capture.scenario.camera.height
        if not (
            data["ok"] is True
            and data["mode"] == "SIMULATED"
            and _int(data["width"], w, w)
            and _int(data["height"], h, h)
            and _number(data["time_s"], 0, 1e9)
            and abs(data["time_s"] - capture.time_s) <= 1e-7
            and _vector(data["intrinsics"], 4, lambda n: _number(n, 1, 4096))
            and _number(data["render_ms"], 0, 3000)
            and _number(data["detection_ms"], 0, 3000)
        ):
            raise ValueError
        if not _int(data["rgb_bytes"], w * h * 3, w * h * 3) or len(rgb) != w * h * 3:
            raise VisionError("Vision worker returned an invalid RGB payload length.")
        candidates, truth = data["detections"], data["ground_truth"]
        if not (
            isinstance(candidates, list)
            and len(candidates) <= 16
            and all(_detection(c, w, h) for c in candidates)
            and data["status"] == ("DETECTED" if candidates else "NO_DETECTION")
            and isinstance(truth, list)
            and len(truth) == len(capture.scenario.balls)
        ):
            raise ValueError
        for row in truth:
            point = row["projected_center"]
            if not _vector(row["world_m"], 2, lambda n: _number(n, -24, 24)) or not _int(
                row["color"], 0, 2
            ):
                raise ValueError
            if point is not None and not _vector(point, 2, lambda n: _number(n, -1e7, 1e7)):
                raise ValueError
        return VisionResult(capture, data, rgb)
    except VisionError:
        raise
    except (ValueError, KeyError, TypeError, RecursionError) as error:
        raise VisionError("Vision worker returned malformed metadata.") from error
