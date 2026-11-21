"""Simulation-only omni kinematics, virtual encoders and waypoint execution."""

import json
from collections import deque
from dataclasses import asdict, dataclass, replace
from math import cos, dist, hypot, pi, radians, sin, tau

from labview_ai.robot.navigation_grid import XY, Arena, Rectangle, plan_route

SLOTS = ("FL", "FR", "RL", "RR")
DT = 0.05
MAX_ITEMS = 20
MAX_FILE = 65536
SCHEMA = "robot-navigation-scenario/v1"


class NavigationError(ValueError):
    pass


@dataclass(frozen=True)
class Wheel:
    slot: str
    x_m: float
    y_m: float
    radius_m: float
    traction_deg: float
    ticks_per_rev: int = 1024


@dataclass(frozen=True)
class Pose:
    x: float
    y: float
    heading: float = 0

    @property
    def xy(self):
        return self.x, self.y


@dataclass(frozen=True)
class Scenario:
    wheels: tuple[Wheel, ...]
    width_m: float
    height_m: float
    footprint_m: float
    start: Pose
    obstacles: tuple[Rectangle, ...]
    waypoints: tuple[XY, ...]
    speed_mps: float = 0.55
    max_wheel_rad_s: float = 16
    encoder_bias_pct: float = 0


def demo_scenario() -> Scenario:
    wheels = tuple(
        Wheel(slot, x, y, 0.05, angle)
        for slot, x, y, angle in zip(
            SLOTS,
            (-0.15, 0.15, -0.15, 0.15),
            (0.18, 0.18, -0.18, -0.18),
            (45, 135, 135, 45),
            strict=True,
        )
    )
    return Scenario(
        wheels,
        6,
        4,
        0.30,
        Pose(0.7, 0.75),
        (Rectangle(2.35, 0, 0.85, 2.6),),
        ((4.9, 1.05), (5.1, 3.0)),
    )


def _bounded(value, low, high):
    return type(value) in (int, float) and low <= value <= high


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))


def _reject(vector, basis):
    for axis in basis:
        along = _dot(vector, axis)
        vector = tuple(x - along * y for x, y in zip(vector, axis, strict=True))
    return vector


def _orthogonal(vectors, tolerance):
    basis = []
    for vector in vectors:
        residual = _reject(vector, basis)
        length = hypot(*residual)
        if length > tolerance:
            basis.append(tuple(x / length for x in residual))
    return tuple(basis)


class OmniKinematics:
    """Ideal conventional omni wheels. Positive traction defines positive wheel speed."""

    def __init__(self, wheels):
        if tuple(w.slot for w in wheels) != SLOTS:
            raise NavigationError("Use wheel positions FL, FR, RL and RR in order.")
        for w in wheels:
            if not _bounded(w.radius_m, 0.005, 1):
                raise NavigationError(f"{w.slot} radius must be 0.005–1 m.")
            if not all(_bounded(x, -2, 2) for x in (w.x_m, w.y_m)):
                raise NavigationError(f"{w.slot} center must be within ±2 m.")
            if not _bounded(w.traction_deg, -360, 360):
                raise NavigationError(f"{w.slot} traction angle must be within ±360°.")
            if type(w.ticks_per_rev) is not int or not 1 <= w.ticks_per_rev <= 1_000_000:
                raise NavigationError(f"{w.slot} encoder must have 1–1,000,000 ticks/rev.")
        self.wheels = wheels
        self.length = max(max(hypot(w.x_m, w.y_m), w.radius_m) for w in wheels)
        rows = []
        for w in wheels:
            tx, ty = cos(radians(w.traction_deg)), sin(radians(w.traction_deg))
            moment = (-w.y_m * tx + w.x_m * ty) / self.length
            rows.append(tuple(v / w.radius_m for v in (tx, ty, moment)))
        self.rows = tuple(rows)
        unit_rows = [tuple(v / hypot(*row) for v in row) for row in rows]
        self._observable = _orthogonal(unit_rows, 1e-6)
        axes = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
        self.supported_axes = tuple(
            name
            for name, axis in zip(("X", "Y", "yaw"), axes, strict=True)
            if hypot(*_reject(axis, self._observable)) < 1e-6
        )
        columns = tuple(zip(*rows, strict=True))
        # Thin QR on a scaled matrix avoids squaring its condition number.
        self._q = _orthogonal(columns, max(hypot(*c) for c in columns) * 1e-7)
        self._r = tuple(tuple(_dot(q, c) for c in columns) for q in self._q)
        self.rank = min(len(self._observable), len(self._q))

    def inverse(self, twist):
        if len(twist) != 3 or not all(_bounded(x, -1000, 1000) for x in twist):
            raise NavigationError("Enter a finite body twist.")
        vector = twist[0], twist[1], twist[2] * self.length
        if hypot(*_reject(vector, self._observable)) > 1e-6 * max(1, hypot(*vector)):
            raise NavigationError("Requested motion is unsupported by this wheel geometry.")
        return tuple(_dot(row, vector) for row in self.rows)

    def forward(self, rates):
        if self.rank != 3:
            raise NavigationError(f"Wheel matrix rank {self.rank}/3 cannot resolve a unique twist.")
        if len(rates) != 4 or not all(_bounded(v, -1e8, 1e8) for v in rates):
            raise NavigationError("Expected four finite wheel rates.")
        values = [0.0] * 3
        for i in reversed(range(3)):
            remainder = sum(self._r[i][j] * values[j] for j in range(i + 1, 3))
            values[i] = (_dot(self._q[i], rates) - remainder) / self._r[i][i]
        return values[0], values[1], values[2] / self.length


def _integrate(pose, twist, interval):
    vx, vy, yaw = twist
    angle = yaw * interval
    if abs(angle) < 1e-7:
        a, b = interval, interval * angle / 2
    else:
        a, b = sin(angle) / yaw, 2 * sin(angle / 2) ** 2 / yaw
    x, y = a * vx - b * vy, b * vx + a * vy
    c, s = cos(pose.heading), sin(pose.heading)
    return Pose(
        pose.x + c * x - s * y, pose.y + s * x + c * y, (pose.heading + angle + pi) % tau - pi
    )


def _validate(config):
    model = OmniKinematics(config.wheels)
    if model.rank != 3:
        axes = ", ".join(model.supported_axes) or "none independently"
        raise NavigationError(f"Wheel matrix rank {model.rank}/3. Supported axes: {axes}.")
    spans = config.width_m, config.height_m
    if not all(_bounded(v, 1, 12) for v in spans):
        raise NavigationError("Arena width and height must each be 1–12 m.")
    minimum = max(hypot(w.x_m, w.y_m) + w.radius_m for w in config.wheels)
    if not _bounded(config.footprint_m, minimum - 1e-9, min(spans) / 2 - 0.01):
        raise NavigationError(
            f"Footprint radius must enclose the wheels ({minimum:.3f} m minimum) and fit the arena."
        )
    if not _bounded(config.speed_mps, 0.02, 1) or not _bounded(config.max_wheel_rad_s, 1, 40):
        raise NavigationError("Use 0.02–1 m/s and a wheel limit of 1–40 rad/s.")
    if not _bounded(config.encoder_bias_pct, -5, 5):
        raise NavigationError("Encoder bias must be within ±5%.")
    if max(len(config.obstacles), len(config.waypoints)) > MAX_ITEMS:
        raise NavigationError(f"Use at most {MAX_ITEMS} obstacles and {MAX_ITEMS} waypoints.")
    for box in config.obstacles:
        if not all(_bounded(v, 0, 12) for v in (box.x, box.y, box.width, box.height)) or (
            min(box.width, box.height) < 0.02
            or box.x + box.width > spans[0] + 1e-9
            or box.y + box.height > spans[1] + 1e-9
        ):
            raise NavigationError(
                "Obstacles must be at least 0.02 m wide and tall and fit inside the arena."
            )
    for point in (*config.waypoints, config.start.xy):
        if len(point) != 2 or not all(_bounded(x, 0, b) for x, b in zip(point, spans, strict=True)):
            raise NavigationError(
                "Start and waypoint XY coordinates must be finite and inside the arena."
            )
    if not _bounded(config.start.heading, -tau, tau):
        raise NavigationError("Start heading must be within ±360°.")
    arena = Arena(*spans, config.obstacles, config.footprint_m)
    if not arena.clear(config.start.xy, config.start.xy):
        raise NavigationError("Start footprint intersects a wall or obstacle.")
    return model, arena


class Simulation:
    def __init__(self, scenario):
        self.scenario = scenario
        self.model, self.arena = _validate(scenario)
        self.truth = self.odometry = scenario.start
        self.truth_trace = deque([self.truth.xy], maxlen=1200)
        self.odom_trace = deque([self.odometry.xy], maxlen=1200)
        self.counts = (0,) * 4
        self.rates = self._encoder = (0.0,) * 4
        self._tick_scales = tuple(w.ticks_per_rev / tau for w in scenario.wheels)
        self.ticks = self.arrived = self._target = 0
        self.route, self.stops = (), ()
        self.route_origin = scenario.start.xy
        self.state, self.detail = "Ready", ""

    def advance(self, twist):
        if self.state == "Collision stop":
            return False
        rates = self.model.inverse(twist)
        ratio = max(1, max(map(abs, rates)) / self.scenario.max_wheel_rad_s)
        rates = tuple(v / ratio for v in rates)
        applied = self.model.forward(rates)
        candidate = _integrate(self.truth, applied, DT)
        # Bound the curved path by padding its chord by an upper bound on arc deviation.
        pad = self.arena.padding + hypot(*applied[:2]) * DT * abs(applied[2]) * DT / 2
        if not replace(self.arena, padding=pad).clear(self.truth.xy, candidate.xy):
            self.state = "Collision stop"
            self.detail = "Virtual footprint would intersect a wall or obstacle. Reset to retry."
            self.rates = (0.0,) * 4
            return False
        bias = self.scenario.encoder_bias_pct / 100
        self._encoder = tuple(
            count + rad * DT * scale * (1 + bias * gain)
            for count, rad, scale, gain in zip(
                self._encoder, rates, self._tick_scales, (1, -0.5, 0.75, -1), strict=True
            )
        )
        ticks = tuple(round(v) for v in self._encoder)
        angles = tuple(
            (new - old) / scale
            for new, old, scale in zip(ticks, self.counts, self._tick_scales, strict=True)
        )
        self.truth = candidate
        self.odometry = _integrate(self.odometry, self.model.forward(angles), 1)
        self.counts, self.rates = ticks, rates
        self.ticks += 1
        self.truth_trace.append(candidate.xy)
        self.odom_trace.append(self.odometry.xy)
        return True

    def route_request(self):
        return (
            replace(self.arena, padding=self.arena.padding + 0.08),
            self.odometry.xy,
            self.scenario.waypoints,
        )

    def use_route(self, result):
        self.route, self.stops = result
        self.route_origin = self.odometry.xy
        self._target = self.arrived = 0
        self._route_start_tick = self.ticks
        self.state, self.detail = "Following", ""

    def route_failed(self, reason):
        self.route, self.stops = (), ()
        self.arrived = 0
        self.state, self.detail = "Route blocked", reason

    def begin_route(self):
        if self.state == "Collision stop":
            raise NavigationError("Reset before retrying from a collision stop.")
        try:
            self.use_route(plan_route(*self.route_request()))
        except ValueError as exc:
            self.route_failed(str(exc))
            raise NavigationError(str(exc)) from exc

    def follow_step(self):
        if self.state != "Following":
            return
        while (
            self._target < len(self.route)
            and dist(self.route[self._target], self.odometry.xy) <= 0.035
        ):
            if self._target in self.stops:
                self.arrived += 1
            self._target += 1
        if self._target == len(self.route):
            self.state, self.detail = "Waypoints reached", "Arrival is based on estimated odometry."
            self.rates = (0.0,) * 4
            return
        if self.ticks - self._route_start_tick >= 24000:
            self.state, self.detail = (
                "Tracking timeout",
                "Check the speed, wheel geometry and encoder bias.",
            )
            self.rates = (0.0,) * 4
            return
        target = self.route[self._target]
        dx, dy = target[0] - self.odometry.x, target[1] - self.odometry.y
        gain = min(self.scenario.speed_mps / hypot(dx, dy), 3)
        c, s = cos(self.odometry.heading), sin(self.odometry.heading)
        self.advance((gain * (c * dx + s * dy), gain * (-s * dx + c * dy), 0))


def scenario_to_json(scenario):
    _validate(scenario)
    return json.dumps(
        {"schema": SCHEMA, "geometry": "hypothetical", "scenario": asdict(scenario)}, indent=2
    )


def scenario_from_json(raw):
    if len(raw) > MAX_FILE:
        raise NavigationError("Scenario file exceeds 64 KiB.")
    try:
        doc = json.loads(raw)
        if doc["schema"] != SCHEMA or doc["geometry"] != "hypothetical":
            raise NavigationError("Open a hypothetical navigation scenario.")
        data = doc["scenario"]
        config = Scenario(
            **{
                **data,
                "wheels": tuple(Wheel(**w) for w in data["wheels"]),
                "start": Pose(**data["start"]),
                "obstacles": tuple(Rectangle(**o) for o in data["obstacles"]),
                "waypoints": tuple(tuple(p) for p in data["waypoints"]),
            }
        )
        _validate(config)
    except NavigationError:
        raise
    except (ValueError, KeyError, TypeError, RecursionError) as exc:
        raise NavigationError("Scenario JSON has invalid fields, units or values.") from exc
    return config


@dataclass(frozen=True)
class MeasuredWheel:
    slot: str
    x_m: float
    y_m: float
    radius_m: float
    traction_deg: float
    evidence: str


@dataclass(frozen=True)
class MeasurementDraft:
    source: str
    wheels: tuple[MeasuredWheel, ...]


def stage_measurements(data):
    """Stage future measurement provenance without replacing simulator values."""
    try:
        if data["schema"] != "robot-wheel-measurements/v1" or data["units"] != "mm":
            raise NavigationError("Expected robot-wheel-measurements/v1 with units mm.")
        source, records = data["source"], data["wheels"]
        if not isinstance(source, str) or not source.strip() or len(source) > 200:
            raise NavigationError("Add a measurement source.")
        if len(records) != 4:
            raise NavigationError("Enter exactly four physical measurement records.")
        by_slot = {}
        for row in records:
            slot, evidence = row["slot"], row["evidence"]
            if slot not in SLOTS or slot in by_slot:
                raise NavigationError("Each wheel position must occur exactly once.")
            if not isinstance(evidence, str) or not evidence.strip() or len(evidence) > 200:
                raise NavigationError(f"{slot} needs measurement evidence.")
            x, y, r, angle = (row[key] for key in ("x_mm", "y_mm", "radius_mm", "traction_deg"))
            if not (
                _bounded(x, -2000, 2000)
                and _bounded(y, -2000, 2000)
                and _bounded(r, 5, 1000)
                and _bounded(angle, -360, 360)
            ):
                raise NavigationError(
                    f"{slot} dimensions or traction angle are outside the supported range."
                )
            by_slot[slot] = MeasuredWheel(slot, x / 1000, y / 1000, r / 1000, angle, evidence)
        return MeasurementDraft(source, tuple(by_slot[slot] for slot in SLOTS))
    except NavigationError:
        raise
    except (TypeError, KeyError) as exc:
        raise NavigationError("Incomplete measurement record or wheel evidence.") from exc
