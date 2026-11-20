"""Read-only local CAD/mesh loading. Units and installed fit are unverified."""

import struct
from dataclasses import dataclass
from math import isfinite
from pathlib import Path

MAX_BYTES = 16 * 1024 * 1024
MAX_FACES = 20_000
Point = tuple[float, float, float]
Triangle = tuple[Point, Point, Point]


class CadError(ValueError):
    """Unsupported, unavailable, corrupt or oversized geometry."""


@dataclass(frozen=True)
class Mesh:
    faces: tuple[Triangle, ...]


def _point(values) -> Point:
    x, y, z = (float(value) for value in values)
    if not all(isfinite(value) and abs(value) <= 1e12 for value in (x, y, z)):
        raise CadError("Geometry contains non-finite or out-of-range coordinates.")
    return (x, y, z)


def _stl(raw):
    if len(raw) >= 84:
        count = struct.unpack_from("<I", raw, 80)[0]
        if len(raw) == 84 + 50 * count:
            if count > MAX_FACES:
                raise CadError("Mesh exceeds 20,000 triangles. Import a simplified copy.")
            for offset in range(84, len(raw), 50):
                coordinates = struct.unpack_from("<9f", raw, offset + 12)
                yield tuple(_point(coordinates[i : i + 3]) for i in (0, 3, 6))
            return
    vertices = []
    source = raw.decode("ascii").strip()
    if not source.startswith("solid") or "endsolid" not in source:
        raise CadError("Invalid STL structure.")
    for line in source.splitlines():
        tokens = line.split()
        if tokens and tokens[0] == "vertex":
            vertices.append(_point(tokens[1:]))
            if len(vertices) == 3:
                yield tuple(vertices)
                vertices.clear()
    if vertices:
        raise CadError("Incomplete STL face.")


def _obj(raw):
    vertices = []
    for line in raw.decode("utf-8-sig").splitlines():
        tokens = line.partition("#")[0].split()
        if not tokens:
            continue
        if tokens[0] == "v":
            vertices.append(_point(tokens[1:4]))
        elif tokens[0] == "f":
            corners = []
            for token in tokens[1:]:
                index = int(token.split("/", 1)[0])
                if index == 0 or not -len(vertices) <= index <= len(vertices):
                    raise CadError("Invalid OBJ vertex index.")
                corners.append(vertices[index - 1 if index > 0 else index])
            if len(corners) != 3:
                # A fan is correct for convex faces. Decline concave/warped inputs
                # conservatively by requiring users to triangulate their own mesh.
                raise CadError("OBJ faces must be triangles. Export a triangulated mesh.")
            yield tuple(corners)


def _step(path):
    try:
        from OCP.BRep import BRep_Tool
        from OCP.BRepMesh import BRepMesh_IncrementalMesh
        from OCP.IFSelect import IFSelect_RetDone
        from OCP.STEPControl import STEPControl_Reader
        from OCP.TopAbs import TopAbs_FACE
        from OCP.TopExp import TopExp_Explorer
        from OCP.TopLoc import TopLoc_Location
        from OCP.TopoDS import TopoDS
    except ImportError as exc:
        raise CadError(
            "STEP conversion requires a local Open Cascade Python backend. "
            "Export a triangulated STL in an authorized CAD tool and import that file."
        ) from exc
    reader = STEPControl_Reader()
    if reader.ReadFile(str(path)) != IFSelect_RetDone:
        raise CadError("Could not read STEP geometry.")
    reader.SetSystemLengthUnit(1.0)  # Open Cascade transfer units in millimeters.
    if not reader.TransferRoots():
        raise CadError("Could not read STEP geometry.")
    shape = reader.OneShape()
    # Tessellation gives approximate bounds suitable for visual review.
    BRepMesh_IncrementalMesh(shape, 0.5)
    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        location = TopLoc_Location()
        triangulation = BRep_Tool.Triangulation_s(TopoDS.Face(explorer.Current()), location)
        if triangulation:
            transform = location.Transformation()
            for index in range(1, triangulation.NbTriangles() + 1):
                corners = triangulation.Triangle(index).Get()
                points = (triangulation.Node(node).Transformed(transform) for node in corners)
                yield tuple(_point((point.X(), point.Y(), point.Z())) for point in points)
        explorer.Next()


def load_mesh(path: str | Path) -> Mesh:
    source = Path(path)
    extension = source.suffix.casefold()
    if extension not in {".stl", ".obj", ".step", ".stp"}:
        raise CadError("Import a local STL, triangulated OBJ, or STEP file.")
    try:
        if not source.is_file() or not 0 < source.stat().st_size <= MAX_BYTES:
            raise CadError("Geometry must be an existing, nonempty file up to 16 MiB.")
        if extension in {".step", ".stp"}:
            model = _step(source)
        else:
            with source.open("rb") as stream:
                raw = stream.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise CadError("Geometry exceeds 16 MiB.")
            model = _stl(raw) if extension == ".stl" else _obj(raw)
        faces = []
        for face in model:
            if len(faces) == MAX_FACES:
                raise CadError("Mesh exceeds 20,000 triangles. Import a simplified copy.")
            faces.append(face)
        if not faces:
            raise CadError("Geometry has no usable faces.")
    except CadError:
        raise
    except (OSError, ValueError, RuntimeError, TypeError, AttributeError, struct.error) as exc:
        raise CadError("The file could not be read as supported geometry.") from exc
    return Mesh(tuple(faces))
