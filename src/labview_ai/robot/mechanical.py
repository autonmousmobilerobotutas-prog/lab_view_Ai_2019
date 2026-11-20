"""Offline mechanical assembly transforms, evidence checks and static estimates."""

from collections import defaultdict
from dataclasses import dataclass, replace
from hashlib import sha256
from math import cos, dist, hypot, isfinite, radians, sin
from pathlib import Path

from labview_ai.robot.cad import MAX_BYTES, CadError, Mesh, Point, load_mesh

SLOTS = ("FL", "FR", "RL", "RR")
MESH_UNITS = {"mm": 1.0, "cm": 10.0, "in": 25.4, "m": 1000.0}
REVIEW_STAGES = (
    "Proposed",
    "Reference CAD inspected",
    "Physically measured",
    "Fit checked",
    "Human reviewed",
    "Physically tested",
)
ZERO = (0.0, 0.0, 0.0)


@dataclass(frozen=True)
class AssemblyAsset:
    identity: str
    component: str
    path: str
    unit: str
    source: str
    license_status: str
    digest: str = ""
    translation: Point = ZERO
    rotation: Point = ZERO
    visible: bool = True


@dataclass(frozen=True)
class Bounds:
    low: Point
    high: Point

    @property
    def dimensions(self) -> Point:
        return tuple(high - low for low, high in zip(self.low, self.high, strict=True))


@dataclass(frozen=True)
class Measurement:
    subject: str = ""
    basis: str = ""
    value_mm: str = ""
    source: str = ""


@dataclass(frozen=True)
class Corner:
    slot: str
    motor: str = ""
    motor_model: str = ""
    bracket: str = ""
    radius_mm: str = ""
    wheel_xyz: str = ""
    shaft_axis: str = ""
    roller: str = ""
    shaft_mm: str = ""
    hub_mm: str = ""
    fasteners: str = ""
    wheel_gap_mm: str = ""
    cable_gap_mm: str = ""
    wrench_gap_mm: str = ""
    source: str = ""


@dataclass(frozen=True)
class MassPoint:
    component: str = ""
    kg: str = ""
    center_xyz: str = ""
    source: str = ""


@dataclass(frozen=True)
class Stability:
    status: str
    center: Point | None = None
    margin_mm: float | None = None
    polygon: tuple[tuple[float, float], ...] = ()


def _hash_file(path: Path) -> str:
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if not 0 < len(raw) <= MAX_BYTES:
        raise CadError("Geometry must be a nonempty file up to 16 MiB.")
    return sha256(raw).hexdigest()


def load_asset(asset: AssemblyAsset) -> tuple[AssemblyAsset, Mesh]:
    """Verify a local reference on every import/reload; leave bytes outside the project."""
    path = Path(asset.path)
    if not path.is_absolute() or str(path).startswith(("//", "\\\\")):
        raise CadError("Select an absolute local CAD path.")
    try:
        path = path.resolve(strict=True)
        if str(path).startswith(("//", "\\\\")):
            raise CadError("Select a local CAD file.")
        if not path.is_file():
            raise CadError("Local CAD file unavailable.")
        if path.suffix.casefold() not in {".step", ".stp", ".stl", ".obj"}:
            raise CadError("Select a local STL, triangulated OBJ, or STEP file.")
        digest = _hash_file(path)
    except (OSError, RuntimeError, ValueError) as exc:
        if isinstance(exc, CadError):
            raise
        raise CadError("Local CAD file unavailable.") from exc
    if asset.digest and digest != asset.digest:
        raise CadError("Imported geometry changed. Remove and reimport it to review the new file.")
    if path.suffix.casefold() in {".step", ".stp"}:
        if asset.unit != "STEP":
            raise CadError("Select STEP file units for this file.")
        scale = 1.0
    elif asset.unit in MESH_UNITS:
        scale = MESH_UNITS[asset.unit]
    else:
        raise CadError("Select the declared mesh unit before importing STL or OBJ.")
    mesh = load_mesh(path)
    try:
        if _hash_file(path) != digest:
            raise CadError("Local CAD file changed during import.")
    except OSError as exc:
        raise CadError("Local CAD file unavailable.") from exc
    if scale != 1:
        mesh = Mesh(tuple(tuple(tuple(v * scale for v in p) for p in face) for face in mesh.faces))
    return replace(asset, digest=digest, path=str(path)), mesh


def _angles(rotation: Point):
    return tuple((cos(radians(angle)), sin(radians(angle))) for angle in rotation)


def _pose(point, translation, angles):
    """Fixed-axis X, then Y, then Z rotation, followed by robot-frame translation."""
    x, y, z = point
    (cx, sx), (cy, sy), (cz, sz) = angles
    y, z = cx * y - sx * z, sx * y + cx * z
    x, z = cy * x + sy * z, -sy * x + cy * z
    return (
        cz * x - sz * y + translation[0],
        sz * x + cz * y + translation[1],
        z + translation[2],
    )


def transform_point(point: Point, translation: Point, rotation: Point) -> Point:
    return _pose(point, translation, _angles(rotation))


def placed_mesh(asset: AssemblyAsset, mesh: Mesh) -> Mesh:
    if asset.translation == ZERO and asset.rotation == ZERO:
        return mesh
    angles = _angles(asset.rotation)
    return Mesh(
        tuple(tuple(_pose(p, asset.translation, angles) for p in face) for face in mesh.faces)
    )


def mesh_bounds(mesh: Mesh) -> Bounds:
    axes = tuple(zip(*(point for face in mesh.faces for point in face)))
    return Bounds(tuple(min(axis) for axis in axes), tuple(max(axis) for axis in axes))


def clearance(first: Bounds, second: Bounds) -> tuple[str, float]:
    overlaps = tuple(
        min(upper_a, upper_b) - max(lower_a, lower_b)
        for lower_a, upper_a, lower_b, upper_b in zip(
            first.low, first.high, second.low, second.high, strict=True
        )
    )
    gap = dist(ZERO, tuple(max(0.0, -length) for length in overlaps))
    if gap > 1e-6:
        return "Bounds separated", gap
    if all(length > 1e-6 for length in overlaps):
        return "Possible overlap", 0.0
    return "Bounds touch", 0.0


def _number(value):
    try:
        result = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return result if isfinite(result) and abs(result) <= 1e6 else None


def parse_vector(raw, size):
    values = tuple(_number(value) for value in raw.split(","))
    return values if len(values) == size and None not in values else None


def review_measurements(rows: tuple[Measurement, ...]) -> tuple[str, ...]:
    measured = defaultdict(set)
    findings = []
    for row in rows:
        key = row.subject.strip()
        value = _number(row.value_mm)
        if (
            not key
            or not row.source.strip()
            or row.basis not in {"Reference", "Measured"}
            or value is None
        ):
            findings.append(
                f"{key or 'Measurement'}: missing measurement basis, finite mm value, or evidence."
            )
        elif row.basis == "Measured":
            measured[key.casefold()].add(value)
    for key, values in measured.items():
        if len(values) > 1:
            findings.append(f"{key}: conflicting measured values; establish method and tolerance.")
    return tuple(findings)


def review_corners(rows: tuple[Corner, ...], motor_ids: dict[str, str]) -> tuple[str, ...]:
    corners = {row.slot: row for row in rows}
    findings = []
    for slot in SLOTS:
        row = corners.get(slot, Corner(slot))
        if not all((row.motor, row.motor_model, row.bracket, row.source)):
            findings.append(
                f"{slot}: record motor label, actual motor and bracket models, and evidence."
            )
        if motor_ids.get(slot) and row.motor and motor_ids[slot].casefold() != row.motor.casefold():
            findings.append(
                f"{slot}: motor label differs from Electrical Engineering ({motor_ids[slot]})."
            )
        radius = _number(row.radius_mm)
        if radius is None or radius <= 0 or parse_vector(row.wheel_xyz, 3) is None:
            findings.append(f"{slot}: enter a positive wheel radius and measured center XYZ (mm).")
        axis = parse_vector(row.shaft_axis, 3)
        if not axis or not any(axis) or not row.roller:
            findings.append(f"{slot}: record a nonzero shaft axis and observed roller direction.")
        shaft, hub = _number(row.shaft_mm), _number(row.hub_mm)
        if not shaft or shaft < 0 or not hub or hub < 0:
            findings.append(f"{slot}: shaft and hub dimensions are missing or invalid.")
        elif shaft > hub:
            findings.append(f"{slot}: measured shaft diameter exceeds the hub bore.")
        if not row.fasteners:
            findings.append(
                f"{slot}: record fastener and mounting-hole size, location and spacing."
            )
        for label, raw in (
            ("frame", row.wheel_gap_mm),
            ("encoder cable", row.cable_gap_mm),
            ("wrench", row.wrench_gap_mm),
        ):
            gap = _number(raw)
            if gap is None or gap <= 0:
                findings.append(f"{slot}: {label} clearance is missing or nonpositive.")
    return tuple(findings)


def _cross(origin, a, b):
    return (a[0] - origin[0]) * (b[1] - origin[1]) - (a[1] - origin[1]) * (b[0] - origin[0])


def _hull(points):
    def side(path):
        edge = []
        for point in path:
            while len(edge) >= 2 and _cross(edge[-2], edge[-1], point) <= 0:
                edge.pop()
            edge.append(point)
        return edge

    ordered = sorted(set(points))
    return tuple(side(ordered)[:-1] + side(reversed(ordered))[:-1])


def stability(
    masses: tuple[MassPoint, ...],
    contacts: tuple[str, ...],
    source: str,
    complete: bool,
) -> Stability:
    if not complete or not masses:
        return Stability("Enter all masses for one load scenario and confirm the list is complete.")
    records = [(_number(item.kg), parse_vector(item.center_xyz, 3)) for item in masses]
    if any(
        not item.component or not item.source or not mass or mass < 0 or point is None
        for item, (mass, point) in zip(masses, records, strict=True)
    ):
        return Stability("Each component needs a cited positive mass (kg) and center XYZ (mm).")
    total = sum(mass for mass, _ in records)
    center = tuple(sum(mass * point[i] for mass, point in records) / total for i in range(3))
    points = tuple(parse_vector(value, 2) for value in contacts)
    if len(points) != 4 or None in points or len(set(points)) != 4 or not source.strip():
        return Stability("Four distinct cited floor-contact XY values are required.", center)
    polygon = _hull(points)
    if len(polygon) < 3:
        return Stability("Floor contacts do not enclose an area.", center)
    margin = min(
        _cross(a, b, center) / hypot(b[0] - a[0], b[1] - a[1])
        for a, b in zip(polygon, polygon[1:] + polygon[:1], strict=True)
    )
    if abs(margin) <= 1e-6:
        return Stability("On support boundary", center, 0.0, polygon)
    status = "Inside support polygon" if margin > 0 else "Outside support polygon"
    return Stability(status, center, margin, polygon)
