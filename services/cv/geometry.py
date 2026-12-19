"""Normalized geometry helpers for zones and line crossing."""

from __future__ import annotations


def point_in_polygon(x: float, y: float, polygon: list[tuple[float, float]] | list[list[float]]) -> bool:
    """Ray casting. Polygon coordinates may be normalized or pixel."""
    if len(polygon) < 3:
        return False
    inside = False
    j = len(polygon) - 1
    for i, point in enumerate(polygon):
        xi, yi = float(point[0]), float(point[1])
        xj, yj = float(polygon[j][0]), float(polygon[j][1])
        intersects = ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-12) + xi)
        if intersects:
            inside = not inside
        j = i
    return inside


def segments_intersect(
    a1: tuple[float, float],
    a2: tuple[float, float],
    b1: tuple[float, float],
    b2: tuple[float, float],
) -> bool:
    def orient(p, q, r) -> float:
        return (q[1] - p[1]) * (r[0] - q[0]) - (q[0] - p[0]) * (r[1] - q[1])

    o1 = orient(a1, a2, b1)
    o2 = orient(a1, a2, b2)
    o3 = orient(b1, b2, a1)
    o4 = orient(b1, b2, a2)
    # Inclusive so a track whose foot lands on the tripwire still counts as a crossing.
    return (o1 * o2 <= 0) and (o3 * o4 <= 0) and not (o1 == 0 and o2 == 0 and o3 == 0 and o4 == 0)


def normalize_point(x: float, y: float, width: int, height: int) -> tuple[float, float]:
    return (x / max(width, 1), y / max(height, 1))
