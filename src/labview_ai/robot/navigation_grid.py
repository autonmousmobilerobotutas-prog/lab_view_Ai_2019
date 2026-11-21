"""Deterministic local routing and swept bounds for a simulated circular footprint."""

from dataclasses import dataclass
from heapq import heappop, heappush
from math import dist, hypot

XY = tuple[float, float]
EPSILON = 1e-9
CELL_M = 0.15


@dataclass(frozen=True)
class Rectangle:
    x: float
    y: float
    width: float
    height: float


@dataclass(frozen=True)
class Arena:
    width: float
    height: float
    rectangles: tuple[Rectangle, ...]
    padding: float

    def clear(self, start: XY, end: XY) -> bool:
        p = self.padding
        if any(
            not p <= x <= self.width - p or not p <= y <= self.height - p for x, y in (start, end)
        ):
            return False
        # Inflated rectangles conservatively bound the disk sweep at corners.
        return not any(
            _intersects(
                start, end, (box.x - p, box.y - p), (box.x + box.width + p, box.y + box.height + p)
            )
            for box in self.rectangles
        )


def _intersects(start, end, low, high) -> bool:
    enter, exit = 0.0, 1.0
    for a, b, lower, upper in zip(start, end, low, high, strict=True):
        delta = b - a
        if abs(delta) < EPSILON:
            if a < lower or a > upper:
                return False
        else:
            t1, t2 = sorted(((lower - a) / delta, (upper - a) / delta))
            enter, exit = max(enter, t1), min(exit, t2)
            if enter > exit:
                return False
    return True


def _grid_path(arena: Arena, start: XY, goal: XY) -> list[XY] | None:
    if arena.clear(start, goal):
        return [goal]
    p = arena.padding
    nx = max(0, int((arena.width - 2 * p) / CELL_M))
    ny = max(0, int((arena.height - 2 * p) / CELL_M))

    def xy(node):
        x, y = node
        return p + x * CELL_M, p + y * CELL_M

    def nearby(point):
        cx, cy = (round((v - p) / CELL_M) for v in point)
        return {
            (x, y)
            for x in range(max(0, cx - 2), min(nx, cx + 2) + 1)
            for y in range(max(0, cy - 2), min(ny, cy + 2) + 1)
            if arena.clear(point, xy((x, y)))
        }

    outgoing, incoming = nearby(start), nearby(goal)
    if not outgoing or not incoming:
        return None
    best = {node: dist(start, xy(node)) for node in outgoing}
    queue = []
    previous = {}
    for node, cost in best.items():
        heappush(queue, (cost + dist(xy(node), goal), cost, node))
    steps = tuple((x, y) for x in (-1, 0, 1) for y in (-1, 0, 1) if x or y)
    while queue:
        _, cost, node = heappop(queue)
        if cost > best[node]:
            continue
        if node in incoming:
            result = [xy(node)]
            while node in previous:
                node = previous[node]
                result.append(xy(node))
            return _shortcuts(arena, start, [*reversed(result), goal])
        for dx, dy in steps:
            other = node[0] + dx, node[1] + dy
            next_cost = cost + CELL_M * hypot(dx, dy)
            if not (0 <= other[0] <= nx and 0 <= other[1] <= ny):
                continue
            if next_cost >= best.get(other, float("inf")) or not arena.clear(xy(node), xy(other)):
                continue
            best[other], previous[other] = next_cost, node
            heappush(queue, (next_cost + dist(xy(other), goal), next_cost, other))
    return None


def _shortcuts(arena, start, points):
    result = []
    index = 0
    while index < len(points):
        last = index
        for i in range(index + 1, len(points)):
            if arena.clear(start, points[i]):
                last = i
        start = points[last]
        result.append(start)
        index = last + 1
    return result


def plan_route(
    arena: Arena, start: XY, waypoints: tuple[XY, ...]
) -> tuple[tuple[XY, ...], tuple[int, ...]]:
    """Return safe route vertices and the indexes of the requested waypoints."""
    if not waypoints:
        raise ValueError("Add at least one waypoint.")
    if not arena.clear(start, start):
        raise ValueError("Start or odometry estimate is too close to a wall or obstacle.")
    route, stops = [], []
    for index, goal in enumerate(waypoints, 1):
        if not arena.clear(goal, goal):
            raise ValueError(f"Waypoint {index} is too close to a wall or obstacle.")
        segment = _grid_path(arena, start, goal)
        if segment is None:
            raise ValueError(f"No route to waypoint {index} on the 0.15 m planning grid.")
        route.extend(segment)
        stops.append(len(route) - 1)
        start = goal
    return tuple(route), tuple(stops)
