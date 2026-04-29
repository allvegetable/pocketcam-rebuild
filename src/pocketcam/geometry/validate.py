from __future__ import annotations

import math
from typing import Any

from shapely.geometry import LineString, Point
from shapely.ops import unary_union

from pocketcam.model import PartModel

from .curves import angle_between


def _ok(value: bool, detail: Any = None) -> dict[str, Any]:
    return {"ok": bool(value), "detail": detail}


def _linearity_error(points: list[tuple[float, float]]) -> float:
    if len(points) < 2:
        return 0.0
    line = LineString([points[0], points[-1]])
    return max(line.distance(Point(p)) for p in points)


def validate_geometry(model: PartModel) -> dict[str, Any]:
    stock = model.stock.polygon
    checks: dict[str, Any] = {}
    checks["student_variant"] = _ok(
        model.variant.d1 == model.variant.tens_digit % 3 and model.variant.d2 == model.variant.ones_digit % 3,
        {"D1": model.variant.d1, "D2": model.variant.d2},
    )
    checks["pocket_count"] = _ok(len(model.pockets) == 3, len(model.pockets))
    checks["island_count"] = _ok(len(model.islands) == 2, len(model.islands))
    expected_channels = 2 if model.variant.d2 == 2 else 0
    checks["channel_count"] = _ok(len(model.channels) == expected_channels, len(model.channels))
    pocket_details = []
    for pocket in model.pockets:
        min_margin = stock.boundary.distance(pocket.polygon)
        pocket_details.append(
            {
                "id": pocket.id,
                "valid": pocket.polygon.is_valid,
                "inside_stock": stock.contains(pocket.polygon),
                "area": round(pocket.polygon.area, 4),
                "stock_margin": round(min_margin, 4),
                "control_points": len(pocket.control_points),
            }
        )
    checks["pockets_valid"] = _ok(
        all(d["valid"] and d["inside_stock"] and d["area"] > 150 and d["stock_margin"] >= model.stock.margin for d in pocket_details),
        pocket_details,
    )
    island_details = []
    for island in model.islands:
        parent = model.pocket_by_id(island.parent_pocket_id)
        hull = island.polygon.convex_hull
        nonconvex_ratio = (hull.area - island.polygon.area) / hull.area if hull.area else 0.0
        parent_tool_center = parent.polygon.difference(unary_union([i.polygon for i in model.islands])).buffer(-model.tool.radius)
        recess = hull.difference(island.polygon).intersection(parent_tool_center)
        channel_intersection = any(island.polygon.intersects(channel.polygon) for channel in model.channels)
        island_details.append(
            {
                "id": island.id,
                "valid": island.polygon.is_valid,
                "inside_parent": parent.polygon.contains(island.polygon),
                "nonconvex_ratio": round(nonconvex_ratio, 4),
                "recess_tool_center_area": round(recess.area, 4),
                "intersects_channel": channel_intersection,
            }
        )
    checks["islands_valid"] = _ok(
        all(
            d["valid"]
            and d["inside_parent"]
            and d["nonconvex_ratio"] >= 0.035
            and d["recess_tool_center_area"] > 1.0
            and not d["intersects_channel"]
            for d in island_details
        ),
        island_details,
    )
    channel_details = []
    for channel in model.channels:
        a = model.pocket_by_id(channel.connects[0])
        b = model.pocket_by_id(channel.connects[1])
        (x0, y0), (x1, y1) = channel.centerline
        direction = (x1 - x0, y1 - y0)
        centroid_direction = (b.polygon.centroid.x - a.polygon.centroid.x, b.polygon.centroid.y - a.polygon.centroid.y)
        line_error = _linearity_error(channel.centerline)
        corridor = channel.polygon.buffer(-model.tool.radius)
        channel_details.append(
            {
                "id": channel.id,
                "width": round(channel.width, 4),
                "exposed_length": round(channel.exposed_length, 4),
                "linearity_error": round(line_error, 8),
                "stable_intersection_a": round(channel.polygon.intersection(a.polygon).area, 4),
                "stable_intersection_b": round(channel.polygon.intersection(b.polygon).area, 4),
                "direction_angle_error": round(angle_between(direction, centroid_direction), 4),
                "tool_center_corridor_area": round(corridor.area, 4),
            }
        )
    checks["channels_valid"] = _ok(
        all(
            8.0 <= d["width"] <= 10.0
            and 14.0 <= d["exposed_length"] <= 16.0
            and d["linearity_error"] <= 1e-6
            and d["stable_intersection_a"] > 8.0
            and d["stable_intersection_b"] > 8.0
            and d["tool_center_corridor_area"] > 10.0
            for d in channel_details
        )
        if model.channels
        else True,
        channel_details,
    )
    tool_center = model.tool_center_region
    connected = len(getattr(tool_center, "geoms", [tool_center])) == 1
    checks["tool_center_region"] = _ok(not tool_center.is_empty and tool_center.area > 1.0, round(tool_center.area, 4))
    checks["tool_center_connected_for_chain"] = _ok(connected if model.variant.d2 == 2 else True, connected)
    checks["multi_level_depth"] = _ok(len(set(model.feature_depths().values())) >= 3, model.feature_depths())
    overall = all(entry["ok"] for entry in checks.values())
    return {"ok": overall, "checks": checks}
