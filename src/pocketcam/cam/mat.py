from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy.spatial import Voronoi
from shapely.geometry import LineString, Point

from pocketcam.model import PartModel
from pocketcam.geometry.curves import sample_ring


def _boundary_samples(model: PartModel, count_per_ring: int = 80) -> list[tuple[float, float]]:
    samples: list[tuple[float, float]] = []
    for poly in getattr(model.target_region, "geoms", [model.target_region]):
        if poly.is_empty:
            continue
        samples.extend(sample_ring(poly.exterior, count_per_ring))
        for interior in poly.interiors:
            samples.extend(sample_ring(interior, max(24, count_per_ring // 3)))
    return samples


def build_medial_axis(model: PartModel) -> dict[str, Any]:
    center_region = model.tool_center_region
    target = model.target_region
    samples = _boundary_samples(model)
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    if len(samples) >= 4 and not center_region.is_empty:
        vor = Voronoi(np.array(samples))
        node_index: dict[tuple[float, float], int] = {}

        def add_node(point: tuple[float, float], radius: float) -> int:
            key = (round(point[0], 5), round(point[1], 5))
            if key in node_index:
                return node_index[key]
            node_id = len(nodes)
            node_index[key] = node_id
            nodes.append({"id": node_id, "x": round(point[0], 5), "y": round(point[1], 5), "clearance_radius": round(radius, 5)})
            return node_id

        for ridge in vor.ridge_vertices:
            if ridge[0] < 0 or ridge[1] < 0:
                continue
            p0 = tuple(float(v) for v in vor.vertices[ridge[0]])
            p1 = tuple(float(v) for v in vor.vertices[ridge[1]])
            line = LineString([p0, p1])
            mid = line.interpolate(0.5, normalized=True)
            if not center_region.contains(mid):
                continue
            clipped = line.intersection(center_region)
            if clipped.is_empty:
                continue
            for segment in getattr(clipped, "geoms", [clipped]):
                if not isinstance(segment, LineString) or segment.length < 0.5:
                    continue
                c0 = tuple(segment.coords[0])
                c1 = tuple(segment.coords[-1])
                r0 = Point(c0).distance(target.boundary)
                r1 = Point(c1).distance(target.boundary)
                n0 = add_node(c0, r0)
                n1 = add_node(c1, r1)
                avg_radius = (r0 + r1) * 0.5
                edges.append(
                    {
                        "source": n0,
                        "target": n1,
                        "length": round(segment.length, 5),
                        "avg_clearance_radius": round(avg_radius, 5),
                        "narrow_throat": avg_radius <= model.tool.radius * 0.75,
                    }
                )
    for channel in model.channels:
        p0, p1 = channel.centerline
        radius = channel.width / 2.0 - model.tool.radius
        n0 = len(nodes)
        nodes.append({"id": n0, "x": round(p0[0], 5), "y": round(p0[1], 5), "clearance_radius": round(radius, 5)})
        n1 = len(nodes)
        nodes.append({"id": n1, "x": round(p1[0], 5), "y": round(p1[1], 5), "clearance_radius": round(radius, 5)})
        edges.append(
            {
                "source": n0,
                "target": n1,
                "length": round(math.hypot(p1[0] - p0[0], p1[1] - p0[1]), 5),
                "avg_clearance_radius": round(radius, 5),
                "narrow_throat": True,
                "channel_id": channel.id,
            }
        )
    narrow_edges = [edge for edge in edges if edge.get("narrow_throat")]
    return {
        "node_count": len(nodes),
        "edge_count": len(edges),
        "nodes": nodes,
        "edges": edges,
        "narrow_throats": narrow_edges,
    }
