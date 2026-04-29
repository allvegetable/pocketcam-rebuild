from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from shapely.affinity import rotate
from shapely.geometry import GeometryCollection, LineString, MultiLineString, MultiPolygon, Point, Polygon
from shapely.ops import unary_union

from pocketcam.model import PartModel, rounded_coords


@dataclass
class ToolpathOperation:
    id: str
    kind: str
    depth: float
    paths: list[list[tuple[float, float]]]
    feed_cut: float
    feed_plunge: float
    safe_z: float
    source: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "depth": self.depth,
            "feed_cut": self.feed_cut,
            "feed_plunge": self.feed_plunge,
            "safe_z": self.safe_z,
            "source": self.source,
            "path_count": len(self.paths),
            "paths": [rounded_coords(path) for path in self.paths],
        }


@dataclass
class ToolpathPlan:
    id: str
    strategy: str
    tool_diameter: float
    stepover: float
    depth_step: float
    operations: list[ToolpathOperation]

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "strategy": self.strategy,
            "tool_diameter": self.tool_diameter,
            "stepover": self.stepover,
            "depth_step": self.depth_step,
            "operations": [op.to_dict() for op in self.operations],
            "metrics": estimate_plan_metrics(self),
        }


def iter_polygons(geom) -> list[Polygon]:
    if geom.is_empty:
        return []
    if isinstance(geom, Polygon):
        return [geom]
    if isinstance(geom, MultiPolygon):
        return list(geom.geoms)
    if isinstance(geom, GeometryCollection):
        return [g for part in geom.geoms for g in iter_polygons(part)]
    return []


def _clean_path(coords, min_points: int = 4) -> list[tuple[float, float]]:
    path = [(float(x), float(y)) for x, y in coords]
    if len(path) < min_points:
        return []
    if path[0] != path[-1]:
        path.append(path[0])
    return path


def contour_paths(region, stepover: float, min_area: float = 0.35) -> list[list[tuple[float, float]]]:
    paths: list[list[tuple[float, float]]] = []
    current = region
    for _ in range(80):
        polys = iter_polygons(current)
        if not polys:
            break
        for poly in polys:
            if poly.area < min_area:
                continue
            outer = _clean_path(poly.exterior.coords)
            if outer:
                paths.append(outer)
            for interior in poly.interiors:
                hole = _clean_path(interior.coords)
                if hole:
                    paths.append(hole)
        current = current.buffer(-stepover)
    return paths


def _lines_from_intersection(geom) -> list[LineString]:
    if geom.is_empty:
        return []
    if isinstance(geom, LineString):
        return [geom]
    if isinstance(geom, MultiLineString):
        return list(geom.geoms)
    if isinstance(geom, GeometryCollection):
        return [line for g in geom.geoms for line in _lines_from_intersection(g)]
    return []


def raster_paths(region, spacing: float, angle_deg: float) -> list[list[tuple[float, float]]]:
    if region.is_empty:
        return []
    rotated = rotate(region, -angle_deg, origin=(0, 0), use_radians=False)
    minx, miny, maxx, maxy = rotated.bounds
    paths: list[list[tuple[float, float]]] = []
    y = miny - spacing
    while y <= maxy + spacing:
        cutter = LineString([(minx - 5.0, y), (maxx + 5.0, y)])
        for segment in _lines_from_intersection(rotated.intersection(cutter)):
            if segment.length < 0.7:
                continue
            back = rotate(segment, angle_deg, origin=(0, 0), use_radians=False)
            coords = [(float(x), float(y0)) for x, y0 in back.coords]
            if len(coords) >= 2:
                paths.append(coords)
        y += spacing
    return paths


def _nearest_sort(paths: list[list[tuple[float, float]]]) -> list[list[tuple[float, float]]]:
    remaining = paths[:]
    if not remaining:
        return []
    ordered = [remaining.pop(0)]
    current = ordered[-1][-1]
    while remaining:
        candidates = [(i, False) for i in range(len(remaining))] + [(i, True) for i in range(len(remaining))]
        idx, reverse = min(
            candidates,
            key=lambda item: math.hypot(
                (remaining[item[0]][-1 if item[1] else 0][0] - current[0]),
                (remaining[item[0]][-1 if item[1] else 0][1] - current[1]),
            ),
        )
        path = remaining.pop(idx)
        if reverse:
            path = list(reversed(path))
        ordered.append(path)
        current = path[-1]
    return ordered


def _sort_operations_for_optimization(operations: list[ToolpathOperation]) -> list[ToolpathOperation]:
    sorted_ops: list[ToolpathOperation] = []
    for op in operations:
        sorted_ops.append(
            ToolpathOperation(
                op.id,
                op.kind,
                op.depth,
                _nearest_sort(op.paths),
                op.feed_cut,
                op.feed_plunge,
                op.safe_z,
                op.source,
            )
        )
    return sorted(sorted_ops, key=lambda op: (op.depth, op.kind, op.id))


def _pocket_region_without_islands(model: PartModel, pocket_id: str):
    pocket = model.pocket_by_id(pocket_id)
    islands = [i.polygon for i in model.islands if i.parent_pocket_id == pocket_id]
    if not islands:
        return pocket.polygon
    return pocket.polygon.difference(unary_union(islands))


def _opening_angle_deg(vector: tuple[float, float]) -> float:
    return math.degrees(math.atan2(vector[1], vector[0]))


def generate_toolpath_plan(model: PartModel, optimized: bool = False) -> ToolpathPlan:
    stepover = model.tool.diameter * (0.48 if optimized else 0.40)
    feed_cut = 420.0 if optimized else 300.0
    feed_plunge = 120.0 if optimized else 100.0
    safe_z = 5.0
    operations: list[ToolpathOperation] = []

    for pocket in model.pockets:
        feature_region = _pocket_region_without_islands(model, pocket.id)
        center_region = feature_region.buffer(-model.tool.radius)
        paths = contour_paths(center_region, stepover)
        operations.append(
            ToolpathOperation(
                f"{'optimized' if optimized else 'baseline'}_contour_{pocket.id}",
                "contour_parallel",
                pocket.depth,
                paths,
                feed_cut,
                feed_plunge,
                safe_z,
                pocket.id,
            )
        )

    for channel in model.channels:
        center_region = channel.polygon.buffer(-model.tool.radius)
        paths = contour_paths(center_region, max(stepover * 0.7, 1.0))
        operations.append(
            ToolpathOperation(
                f"{'optimized' if optimized else 'baseline'}_channel_{channel.id}",
                "channel_clear",
                channel.depth,
                paths,
                feed_cut,
                feed_plunge,
                safe_z,
                channel.id,
            )
        )

    all_islands = unary_union([i.polygon for i in model.islands])
    for island in model.islands:
        parent = model.pocket_by_id(island.parent_pocket_id)
        parent_target = parent.polygon.difference(all_islands)
        parent_center = parent_target.buffer(-model.tool.radius)
        finish_paths = []
        candidate_rings: list[LineString] = []
        for poly in iter_polygons(parent_center):
            for interior in poly.interiors:
                ring = LineString(interior.coords)
                candidate_rings.append(ring)
        if candidate_rings:
            ring = min(candidate_rings, key=lambda candidate: candidate.distance(island.polygon))
            if ring.distance(island.polygon) <= model.tool.radius * 1.35:
                finish_paths.append([(float(x), float(y)) for x, y in ring.coords])
        if not finish_paths:
            offset = island.polygon.buffer(model.tool.radius, join_style=1)
            valid_line = offset.boundary.difference(island.polygon.buffer(1e-4))
            for line in _lines_from_intersection(valid_line):
                coords = list(line.coords)
                if len(coords) >= 4:
                    finish_paths.append([(float(x), float(y)) for x, y in coords])
        operations.append(
            ToolpathOperation(
                f"{'optimized' if optimized else 'baseline'}_island_finish_{island.id}",
                "island_finish",
                parent.depth,
                finish_paths,
                feed_cut,
                feed_plunge,
                safe_z,
                island.id,
            )
        )

        recess = island.polygon.convex_hull.difference(island.polygon).intersection(parent_center)
        angle = _opening_angle_deg(island.opening_vector)
        recess_paths = raster_paths(recess, spacing=1.0, angle_deg=angle)
        if not recess_paths:
            recess_paths = contour_paths(recess, stepover=1.0)
        if optimized:
            recess_paths = _nearest_sort(recess_paths)
        operations.append(
            ToolpathOperation(
                f"island_recess_clear_{island.id}",
                "island_recess_clear",
                parent.depth,
                recess_paths,
                feed_cut,
                feed_plunge,
                safe_z,
                island.id,
            )
        )

    if optimized:
        operations = _sort_operations_for_optimization(operations)
    return ToolpathPlan(
        id="optimized" if optimized else "baseline",
        strategy="nearest-neighbor ordering + larger stepover/feed" if optimized else "contour-parallel baseline",
        tool_diameter=model.tool.diameter,
        stepover=stepover,
        depth_step=2.0,
        operations=operations,
    )


def path_length(path: list[tuple[float, float]]) -> float:
    return sum(math.hypot(x1 - x0, y1 - y0) for (x0, y0), (x1, y1) in zip(path, path[1:]))


def estimate_plan_metrics(plan: ToolpathPlan) -> dict[str, float]:
    cut_length = 0.0
    rapid_length = 0.0
    plunge_count = 0
    current: tuple[float, float] | None = None
    for op in plan.operations:
        for path in op.paths:
            if len(path) < 2:
                continue
            cut_length += path_length(path)
            if current is not None:
                rapid_length += math.hypot(path[0][0] - current[0], path[0][1] - current[1])
            current = path[-1]
            plunge_count += 1
    avg_feed = sum(op.feed_cut for op in plan.operations) / max(len(plan.operations), 1)
    avg_plunge = sum(op.feed_plunge for op in plan.operations) / max(len(plan.operations), 1)
    estimated_time = cut_length / avg_feed + rapid_length / 1000.0 + plunge_count * 5.0 / avg_plunge
    return {
        "cut_length_mm": round(cut_length, 4),
        "rapid_length_mm": round(rapid_length, 4),
        "plunge_count": float(plunge_count),
        "estimated_time_min": round(estimated_time, 4),
    }


def swept_region(plan: ToolpathPlan, radius: float):
    lines = []
    for op in plan.operations:
        for path in op.paths:
            if len(path) >= 2:
                lines.append(LineString(path).buffer(radius, cap_style=1, join_style=1))
    if not lines:
        return Polygon()
    return unary_union(lines)


def validate_toolpath(model: PartModel, plan: ToolpathPlan) -> dict[str, Any]:
    checks: dict[str, Any] = {}
    target = model.target_region
    swept = swept_region(plan, model.tool.radius)
    uncovered = target.difference(swept)
    uncovered_ratio = uncovered.area / target.area if target.area else 1.0
    island_ids = {island.id for island in model.islands}
    op_ids = {op.id for op in plan.operations}
    recess_ok = all(f"island_recess_clear_{iid}" in op_ids for iid in island_ids)
    finish_ok = all(any(op.source == iid and op.kind == "island_finish" for op in plan.operations) for iid in island_ids)
    bounds_ok = True
    collision_ok = True
    stock = model.stock.polygon
    for op in plan.operations:
        for path in op.paths:
            for point in path:
                if not stock.covers(Point(point)):
                    bounds_ok = False
            line = LineString(path) if len(path) >= 2 else None
            if line is not None and line.intersects(model.island_region.buffer(-1e-5)):
                collision_ok = False
    checks["coverage"] = {"ok": uncovered_ratio <= 0.035, "detail": round(uncovered_ratio, 6)}
    checks["island_finish"] = {"ok": finish_ok, "detail": sorted(island_ids)}
    checks["island_recess"] = {"ok": recess_ok, "detail": sorted(op_ids)}
    checks["stock_bounds"] = {"ok": bounds_ok, "detail": None}
    checks["island_collision"] = {"ok": collision_ok, "detail": None}
    checks["non_empty"] = {"ok": any(op.paths for op in plan.operations), "detail": len(plan.operations)}
    return {"ok": all(c["ok"] for c in checks.values()), "checks": checks}
