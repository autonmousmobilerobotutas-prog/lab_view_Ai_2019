"""Persistence and bounded replies for hypothetical manipulator scenarios."""

import json
from dataclasses import asdict, astuple, dataclass, fields
from math import isfinite, pi

from labview_ai.robot.navigation import Pose
from labview_ai.robot.vision import Block

SCHEMA = "robot-manipulation-scenario/v1"
MAX_JSON = 65536
MAX_FRAME = 8192
MAX_OBJECTS = 16
PHASES = frozenset(
    "IDLE READY HOMING MOVING OPENING CLOSING LOWERING GRASP_CLOSING GRASP_CHECK "
    "HOLDING LIFTING CARRY_READY LOWERING_FOR_RELEASE RELEASING RELEASED FAULT STOPPED".split()
)


class ManipulationError(ValueError):
    pass


@dataclass(frozen=True)
class Object:
    id: int
    shape: int
    diameter: float
    mass: float
    x: float
    y: float


@dataclass(frozen=True)
class Scenario:
    lift_min: float = 0
    lift_max: float = 0.65
    initial_lift: float = 0.30
    speed: float = 0.28
    acceleration: float = 0.60
    open_min: float = 0.02
    open_max: float = 0.32
    jaw_speed: float = 0.20
    mount_x: float = 0
    mount_y: float = 0.48
    mount_z: float = 0.10
    approach_deg: float = 0
    lateral: float = 0.04
    approach: float = 0.10
    vertical: float = 0.018
    carry_clearance: float = 0.08
    max_mass: float = 0.45
    objects: tuple[Object, ...] = ()
    blockers: tuple[Block, ...] = ()


@dataclass(frozen=True)
class Snapshot:
    state: str
    reason: str
    rejection: str
    tick: int
    lift: float
    target: float
    velocity: float
    opening: float
    jaw_target: float
    held: int
    stationary: bool
    lower: bool
    upper: bool
    busy: bool
    accepted: bool
    pose: Pose
    objects: tuple[tuple[int, tuple[float, float, float]], ...]
    attachment: tuple[float, float, float] | None


def demo(far=False):
    return Scenario(objects=(Object(1, 0, 0.26, 0.18, 0.70, 2.05 if far else 1.23),))


def _num(value, low, high):
    return type(value) in (float, int) and low <= value <= high and isfinite(value)


def _int(value, low, high):
    return type(value) is int and low <= value <= high


def validate(s, navigation_blocks=()):
    ranges = (
        (s.lift_min, 0, 0.5),
        (s.lift_max, 0.04, 1.2),
        (s.initial_lift, 0, 1.2),
        (s.speed, 0.03, 1),
        (s.acceleration, 0.05, 4),
        (s.open_min, 0.005, 0.4),
        (s.open_max, 0.025, 0.7),
        (s.jaw_speed, 0.04, 0.8),
        (s.mount_x, -1, 1),
        (s.mount_y, -1, 1),
        (s.mount_z, 0.04, 1),
        (s.approach_deg, -180, 180),
        (s.lateral, 0.005, 0.2),
        (s.approach, 0.01, 0.35),
        (s.vertical, 0.002, 0.05),
        (s.carry_clearance, 0.02, 0.4),
        (s.max_mass, 0.01, 3),
    )
    if not all(_num(*bounds) for bounds in ranges) or not (
        s.lift_min <= s.initial_lift <= s.lift_max
        and s.lift_max >= s.lift_min + 0.04
        and s.open_max >= s.open_min + 0.02
    ):
        raise ManipulationError("Invalid hypothetical lift, jaw, tool or tolerance configuration.")
    blocks = (*s.blockers, *navigation_blocks)
    if len(s.objects) > MAX_OBJECTS or len(blocks) > 24:
        raise ManipulationError("Use at most 16 objects and 24 total obstructions.")
    ids = set()
    for obj in s.objects:
        if not (
            _int(obj.id, 1, 9999)
            and obj.id not in ids
            and _int(obj.shape, 0, 1)
            and _num(obj.diameter, 0.01, 0.8)
            and _num(obj.mass, 0.005, 5)
            and _num(obj.x, -24, 24)
            and _num(obj.y, -24, 24)
        ):
            raise ManipulationError("Invalid or duplicate virtual object.")
        ids.add(obj.id)
    for block in blocks:
        if not all(
            _num(*data)
            for data in (
                (block.x, -24, 24),
                (block.y, -24, 24),
                (block.width, 0.02, 12),
                (block.depth, 0.02, 12),
                (block.height, 0.02, 3),
            )
        ):
            raise ManipulationError("Invalid virtual obstruction.")


def to_json(scenario):
    validate(scenario)
    return json.dumps(
        {"schema": SCHEMA, "mode": "SIMULATED", "scenario": asdict(scenario)}, indent=2
    )


def from_json(raw):
    try:
        if not isinstance(raw, (bytes, str)) or len(raw) > MAX_JSON:
            raise ManipulationError("The scene exceeds 64 KiB or is unreadable.")
        doc = json.loads(raw)
        if doc["schema"] != SCHEMA or doc["mode"] != "SIMULATED":
            raise ManipulationError("Select a version 1 simulated manipulation scenario.")
        s = doc["scenario"]
        config = Scenario(
            **{
                **s,
                "objects": tuple(Object(**row) for row in s["objects"]),
                "blockers": tuple(Block(**row) for row in s["blockers"]),
            }
        )
        validate(config)
        return config
    except ManipulationError:
        raise
    except (KeyError, RecursionError, TypeError, ValueError) as error:
        raise ManipulationError("Invalid simulated manipulation scenario.") from error


def config_fields(scenario, pose, navigation_blocks):
    validate(scenario, navigation_blocks)
    blocks = (*scenario.blockers, *navigation_blocks)
    return (
        *astuple(pose),
        *(
            getattr(scenario, field.name)
            for field in fields(scenario)
            if field.name not in ("objects", "blockers")
        ),
        len(scenario.objects),
        len(blocks),
        *(v for obj in scenario.objects for v in astuple(obj)),
        *(v for block in blocks for v in astuple(block)),
    )


def frame(request, command, values=()):
    raw = " ".join(map(str, ("MANIP1", request, command, *values))).encode("ascii")
    if len(raw) > MAX_FRAME:
        raise ManipulationError("Manipulation request exceeds 8 KiB.")
    return raw + b"\n"


def _vec(value, low, high):
    if not isinstance(value, list) or len(value) != 3 or not all(_num(n, low, high) for n in value):
        raise ValueError
    return tuple(value)


def decode(raw, request):
    try:
        if len(raw) > MAX_FRAME + 1:
            raise ValueError
        data = json.loads(raw)
        if not _int(data["version"], 1, 1) or not _int(data["id"], request, request):
            raise ValueError
        if data["ok"] is False:
            message = data["error"]
            if isinstance(message, str) and message.isprintable() and 0 < len(message) <= 180:
                raise ManipulationError(f"Worker protocol rejected request: {message}")
            raise ValueError
        if data["ok"] is not True or data["mode"] != "SIMULATED" or data["state"] not in PHASES:
            raise ValueError
        for key in ("accepted", "lower", "upper", "stationary", "busy"):
            if type(data[key]) is not bool:
                raise ValueError
        for key in ("reason", "rejection"):
            note = data[key]
            if not isinstance(note, str) or len(note) > 180 or (note and not note.isprintable()):
                raise ValueError
        if not (
            _int(data["tick"], 0, 100000000)
            and _int(data["held"], 0, 9999)
            and _num(data["lift"], 0, 1.2)
            and _num(data["target"], 0, 1.2)
            and _num(data["velocity"], -1.00001, 1.00001)
            and _num(data["opening"], 0.00499, 0.70001)
            and _num(data["jaw_target"], 0.005, 0.7)
            and isinstance(data["objects"], list)
            and len(data["objects"]) <= MAX_OBJECTS
        ):
            raise ValueError
        pose = Pose(*_vec(data["pose"], -24, 24))
        if not -2 * pi <= pose.heading <= 2 * pi:
            raise ValueError
        ids = set()
        locations = []
        for obj in data["objects"]:
            identifier = obj["id"]
            if not _int(identifier, 1, 9999) or identifier in ids:
                raise ValueError
            ids.add(identifier)
            xyz = _vec(obj["position"], -28, 28)
            if not _num(xyz[2], 0, 3):
                raise ValueError
            locations.append((identifier, xyz))
        held = data["held"]
        if held and held not in ids or (held == 0) != (data["attachment"] is None):
            raise ValueError
        values = {field.name: data[field.name] for field in fields(Snapshot)}
        return Snapshot(
            **{
                **values,
                "pose": pose,
                "objects": tuple(locations),
                "attachment": _vec(data["attachment"], -2, 2) if held else None,
            }
        )
    except ManipulationError:
        raise
    except (ValueError, KeyError, TypeError, RecursionError) as error:
        raise ManipulationError("Invalid simulated manipulation protocol reply.") from error
