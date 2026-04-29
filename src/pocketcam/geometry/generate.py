from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from shapely.geometry import LineString, Polygon

from pocketcam.model import Channel, Island, PartModel, Pocket, Stock, Tool
from pocketcam.student_id import StudentVariant, variant_from_student_id

from .curves import angle_between, catmull_rom_closed, polygon_from_curve, rotate_point, sample_polygon_boundary, unit_vector


@dataclass(frozen=True)
class PocketLayout:
    center: tuple[float, float]
    rx: float
    ry: float


DEPTHS = {"P1": -4.0, "P2": -7.0, "P3": -11.0}


def _layouts_for_variant(variant: StudentVariant) -> list[PocketLayout]:
    if variant.d2 == 2:
        return [
            PocketLayout((16.5, 40.0), 8.5, 16.0),
            PocketLayout((50.0, 40.0), 11.0, 19.0),
            PocketLayout((84.5, 40.0), 9.3, 17.0),
        ]
    if variant.d2 == 1:
        return [
            PocketLayout((19.0, 24.0), 10.0, 15.0),
            PocketLayout((52.0, 53.0), 12.0, 18.0),
            PocketLayout((80.0, 31.0), 10.0, 16.0),
        ]
    return [
        PocketLayout((31.0, 38.0), 10.0, 15.5),
        PocketLayout((50.0, 43.0), 11.5, 18.0),
        PocketLayout((67.5, 37.0), 10.0, 16.0),
    ]


def _base_control_points(style: int, seed: int) -> list[tuple[float, float]]:
    rng = np.random.default_rng(seed)
    if style == 0:
        pts = [
            (1.00, 0.00),
            (0.55, 0.95),
            (-0.35, 0.88),
            (-1.00, 0.15),
            (-0.60, -0.82),
            (0.20, -1.00),
            (0.90, -0.45),
        ]
        return [(x + rng.uniform(-0.04, 0.04), y + rng.uniform(-0.04, 0.04)) for x, y in pts]
    if style == 2:
        pts = [
            (1.00, 0.00),
            (0.78, 0.55),
            (0.18, 1.00),
            (-0.55, 0.82),
            (-1.00, 0.10),
            (-0.70, -0.70),
            (0.05, -1.00),
            (0.82, -0.45),
        ]
        return [(x + rng.uniform(-0.05, 0.05), y + rng.uniform(-0.05, 0.05)) for x, y in pts]
    pts = [
        (1.00, 0.00),
        (0.78, 0.56),
        (0.28, 1.00),
        (-0.35, 0.92),
        (-0.93, 0.34),
        (-0.86, -0.45),
        (-0.18, -1.00),
        (0.54, -0.80),
        (0.92, -0.30),
    ]
    return [(x + rng.uniform(-0.035, 0.035), y + rng.uniform(-0.035, 0.035)) for x, y in pts]


def _make_pocket(pocket_id: str, layout: PocketLayout, variant: StudentVariant, seed: int) -> Pocket:
    local = _base_control_points(variant.d1, seed)
    digit_bias = (variant.tens_digit + variant.ones_digit + seed) * 0.002
    controls = [
        (
            layout.center[0] + layout.rx * (x + digit_bias * math.sin(i)),
            layout.center[1] + layout.ry * (y + digit_bias * math.cos(i)),
        )
        for i, (x, y) in enumerate(local)
    ]
    samples = catmull_rom_closed(controls, samples_per_segment=20 if variant.d1 else 5)
    poly = polygon_from_curve(samples)
    return Pocket(pocket_id, poly, DEPTHS[pocket_id], controls)


def _search_channel(a: Pocket, b: Pocket, channel_id: str, width: float = 9.0) -> Channel:
    samples_a = sample_polygon_boundary(a.polygon, 260)
    samples_b = sample_polygon_boundary(b.polygon, 260)
    centroid_direction = (
        b.polygon.centroid.x - a.polygon.centroid.x,
        b.polygon.centroid.y - a.polygon.centroid.y,
    )
    target_y = (a.polygon.centroid.y + b.polygon.centroid.y) / 2.0
    best: tuple[float, tuple[float, float], tuple[float, float], float] | None = None
    for pa in samples_a:
        for pb in samples_b:
            vx = pb[0] - pa[0]
            vy = pb[1] - pa[1]
            dist = math.hypot(vx, vy)
            if not 14.0 <= dist <= 16.0:
                continue
            if angle_between((vx, vy), centroid_direction) > 22.0:
                continue
            mid_y = (pa[1] + pb[1]) * 0.5
            score = abs(dist - 15.0) + 0.05 * abs(mid_y - target_y) + 0.015 * abs(vy)
            if best is None or score < best[0]:
                best = (score, pa, pb, dist)
    if best is None:
        raise RuntimeError(f"could not find a valid 14-16 mm channel between {a.id} and {b.id}")
    _, pa, pb, _ = best
    ux, uy = unit_vector((pb[0] - pa[0], pb[1] - pa[1]))
    start = (pa[0] - 2.0 * ux, pa[1] - 2.0 * uy)
    end = (pb[0] + 2.0 * ux, pb[1] + 2.0 * uy)
    centerline = [pa, pb]
    exposed = LineString(centerline).length
    poly = LineString([start, end]).buffer(width / 2.0, cap_style=2, join_style=2)
    depth = max(a.depth, b.depth)
    return Channel(channel_id, poly, depth, width, exposed, centerline, (a.id, b.id))


def _make_concave_island(
    island_id: str,
    parent_id: str,
    center: tuple[float, float],
    size: tuple[float, float],
    opening_vector: tuple[float, float],
) -> Island:
    opening = unit_vector(opening_vector)
    angle = math.atan2(opening[1], opening[0])
    rx, ry = size
    points: list[tuple[float, float]] = []
    controls: list[tuple[float, float]] = []
    for t in np.linspace(-math.pi, math.pi, 220, endpoint=False):
        notch = 0.90 * math.exp(-((t / 0.65) ** 2))
        shoulder = 0.45 * math.exp(-(((abs(t) - 0.82) / 0.32) ** 2))
        x = rx * (math.cos(t) - notch + shoulder)
        y = ry * math.sin(t) * (1.0 - 0.05 * math.exp(-((t / 0.70) ** 2)))
        local = rotate_point((x, y), angle)
        points.append((center[0] + local[0], center[1] + local[1]))
    for t in np.linspace(-math.pi, math.pi, 10, endpoint=False):
        notch = 0.90 * math.exp(-((t / 0.65) ** 2))
        shoulder = 0.45 * math.exp(-(((abs(t) - 0.82) / 0.32) ** 2))
        local = rotate_point((rx * (math.cos(t) - notch + shoulder), ry * math.sin(t)), angle)
        controls.append((center[0] + local[0], center[1] + local[1]))
    poly = polygon_from_curve(points)
    return Island(island_id, poly, parent_id, opening, controls)


def _channel_midpoint(channel: Channel) -> tuple[float, float]:
    (x0, y0), (x1, y1) = channel.centerline
    return ((x0 + x1) * 0.5, (y0 + y1) * 0.5)


def _make_islands(pockets: list[Pocket], channels: list[Channel], variant: StudentVariant) -> list[Island]:
    pocket_map = {p.id: p for p in pockets}
    if channels:
        c12_mid = _channel_midpoint(channels[0])
        c23_mid = _channel_midpoint(channels[-1])
        p2_center = (pocket_map["P2"].polygon.centroid.x, pocket_map["P2"].polygon.centroid.y + 8.5)
        p3_center = (pocket_map["P3"].polygon.centroid.x + 0.5, pocket_map["P3"].polygon.centroid.y + 6.5)
        i1_vec = (c12_mid[0] - p2_center[0], c12_mid[1] - p2_center[1])
        i2_vec = (c23_mid[0] - p3_center[0], c23_mid[1] - p3_center[1])
    else:
        p2_center = (pocket_map["P2"].polygon.centroid.x, pocket_map["P2"].polygon.centroid.y + 7.0)
        p3_center = (pocket_map["P3"].polygon.centroid.x, pocket_map["P3"].polygon.centroid.y + 6.0)
        i1_vec = (-1.0, -0.35 if variant.d2 != 1 else 0.2)
        i2_vec = (-1.0, -0.4)
    islands = [
        _make_concave_island("I1", "P2", p2_center, (5.5, 6.5), i1_vec),
        _make_concave_island("I2", "P3", p3_center, (5.6, 6.6), i2_vec),
    ]
    for island in islands:
        parent = pocket_map[island.parent_pocket_id].polygon
        if not parent.contains(island.polygon):
            scaled = island.polygon.buffer(-0.35)
            if scaled.is_empty or not parent.contains(scaled):
                raise RuntimeError(f"{island.id} is not contained by {island.parent_pocket_id}")
            island.polygon = scaled
    return islands


def generate_part_model(student_id: str | int) -> PartModel:
    variant = variant_from_student_id(student_id)
    stock = Stock()
    tool = Tool()
    layouts = _layouts_for_variant(variant)
    pockets = [_make_pocket(f"P{i + 1}", layout, variant, seed=i + 1) for i, layout in enumerate(layouts)]
    channels: list[Channel] = []
    if variant.d2 == 2:
        channels = [
            _search_channel(pockets[0], pockets[1], "C12"),
            _search_channel(pockets[1], pockets[2], "C23"),
        ]
    islands = _make_islands(pockets, channels, variant)
    parameters = {
        "depths": DEPTHS,
        "channel_width": 9.0,
        "channel_target_exposed_length": 15.0,
        "curve_algorithm": "closed centripetal Catmull-Rom spline",
        "island_algorithm": "direct closed non-convex curve with rotated concavity",
        "channel_algorithm": "boundary sampling and straight candidate sweep",
    }
    return PartModel(variant, stock, tool, pockets, islands, channels, parameters)
