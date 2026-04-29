from __future__ import annotations

import math
from collections.abc import Iterable

import numpy as np
from shapely.geometry import LinearRing, LineString, Point, Polygon
from shapely.ops import nearest_points


def unit_vector(vector: tuple[float, float]) -> tuple[float, float]:
    x, y = vector
    length = math.hypot(x, y)
    if length == 0:
        return (1.0, 0.0)
    return (x / length, y / length)


def angle_between(a: tuple[float, float], b: tuple[float, float]) -> float:
    ax, ay = unit_vector(a)
    bx, by = unit_vector(b)
    dot = max(-1.0, min(1.0, ax * bx + ay * by))
    return math.degrees(math.acos(dot))


def rotate_point(point: tuple[float, float], angle_rad: float) -> tuple[float, float]:
    x, y = point
    ca = math.cos(angle_rad)
    sa = math.sin(angle_rad)
    return (x * ca - y * sa, x * sa + y * ca)


def catmull_rom_closed(
    control_points: Iterable[tuple[float, float]],
    samples_per_segment: int = 18,
    alpha: float = 0.5,
) -> list[tuple[float, float]]:
    """Sample a closed centripetal Catmull-Rom curve."""
    pts = [np.array(p, dtype=float) for p in control_points]
    if len(pts) < 4:
        raise ValueError("closed Catmull-Rom needs at least four control points")

    def tj(ti: float, pi: np.ndarray, pj: np.ndarray) -> float:
        dist = np.linalg.norm(pj - pi)
        return ti + dist**alpha

    samples: list[tuple[float, float]] = []
    n = len(pts)
    for i in range(n):
        p0 = pts[(i - 1) % n]
        p1 = pts[i]
        p2 = pts[(i + 1) % n]
        p3 = pts[(i + 2) % n]
        t0 = 0.0
        t1 = tj(t0, p0, p1)
        t2 = tj(t1, p1, p2)
        t3 = tj(t2, p2, p3)
        if min(t1 - t0, t2 - t1, t3 - t2) <= 1e-9:
            continue
        for t in np.linspace(t1, t2, samples_per_segment, endpoint=False):
            a1 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1
            a2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2
            a3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
            b1 = (t2 - t) / (t2 - t0) * a1 + (t - t0) / (t2 - t0) * a2
            b2 = (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3
            c = (t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2
            samples.append((float(c[0]), float(c[1])))
    return samples


def polygon_from_curve(points: list[tuple[float, float]]) -> Polygon:
    poly = Polygon(points)
    if not poly.exterior.is_ccw:
        poly = Polygon(list(reversed(points)))
    if not poly.is_valid:
        poly = poly.buffer(0)
    return poly


def sample_ring(ring: LinearRing, count: int) -> list[tuple[float, float]]:
    line = LineString(ring.coords)
    return [(p.x, p.y) for p in (line.interpolate(i / count, normalized=True) for i in range(count))]


def sample_polygon_boundary(polygon: Polygon, count: int = 240) -> list[tuple[float, float]]:
    return sample_ring(polygon.exterior, count)


def nearest_boundary_pair(a: Polygon, b: Polygon) -> tuple[tuple[float, float], tuple[float, float]]:
    pa, pb = nearest_points(a.boundary, b.boundary)
    return (pa.x, pa.y), (pb.x, pb.y)


def point_tuple(point: Point) -> tuple[float, float]:
    return (float(point.x), float(point.y))

