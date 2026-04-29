from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from shapely.geometry import Polygon, box, mapping
from shapely.ops import unary_union

from .student_id import StudentVariant


def _round_float(value: float, digits: int = 6) -> float:
    return round(float(value), digits)


def rounded_coords(coords: Any, digits: int = 6) -> list[list[float]]:
    return [[_round_float(x, digits), _round_float(y, digits)] for x, y in coords]


def polygon_shell(polygon: Polygon) -> list[list[float]]:
    return rounded_coords(polygon.exterior.coords)


@dataclass(frozen=True)
class Stock:
    width: float = 100.0
    height: float = 80.0
    thickness: float = 20.0
    margin: float = 3.0

    @property
    def polygon(self) -> Polygon:
        return box(0.0, 0.0, self.width, self.height)

    def to_dict(self) -> dict[str, float]:
        return {
            "width": self.width,
            "height": self.height,
            "thickness": self.thickness,
            "margin": self.margin,
        }


@dataclass(frozen=True)
class Tool:
    diameter: float = 6.0
    flat: bool = True

    @property
    def radius(self) -> float:
        return self.diameter / 2.0

    def to_dict(self) -> dict[str, float | bool]:
        return {"diameter": self.diameter, "radius": self.radius, "flat": self.flat}


@dataclass
class Pocket:
    id: str
    polygon: Polygon
    depth: float
    control_points: list[tuple[float, float]]

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "depth": self.depth,
            "area": _round_float(self.polygon.area),
            "bounds": [_round_float(v) for v in self.polygon.bounds],
            "control_points": rounded_coords(self.control_points),
            "shell": polygon_shell(self.polygon),
        }


@dataclass
class Channel:
    id: str
    polygon: Polygon
    depth: float
    width: float
    exposed_length: float
    centerline: list[tuple[float, float]]
    connects: tuple[str, str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "depth": self.depth,
            "width": _round_float(self.width),
            "exposed_length": _round_float(self.exposed_length),
            "centerline": rounded_coords(self.centerline),
            "connects": list(self.connects),
            "shell": polygon_shell(self.polygon),
        }


@dataclass
class Island:
    id: str
    polygon: Polygon
    parent_pocket_id: str
    opening_vector: tuple[float, float]
    control_points: list[tuple[float, float]]

    def to_dict(self) -> dict[str, Any]:
        hull = self.polygon.convex_hull
        nonconvex_ratio = (hull.area - self.polygon.area) / hull.area if hull.area else 0.0
        return {
            "id": self.id,
            "parent_pocket_id": self.parent_pocket_id,
            "area": _round_float(self.polygon.area),
            "bounds": [_round_float(v) for v in self.polygon.bounds],
            "opening_vector": [_round_float(self.opening_vector[0]), _round_float(self.opening_vector[1])],
            "nonconvex_ratio": _round_float(nonconvex_ratio),
            "control_points": rounded_coords(self.control_points),
            "shell": polygon_shell(self.polygon),
        }


@dataclass
class PartModel:
    variant: StudentVariant
    stock: Stock
    tool: Tool
    pockets: list[Pocket] = field(default_factory=list)
    islands: list[Island] = field(default_factory=list)
    channels: list[Channel] = field(default_factory=list)
    parameters: dict[str, Any] = field(default_factory=dict)

    def pocket_by_id(self, pocket_id: str) -> Pocket:
        for pocket in self.pockets:
            if pocket.id == pocket_id:
                return pocket
        raise KeyError(pocket_id)

    @property
    def pocket_channel_region(self):
        return unary_union([p.polygon for p in self.pockets] + [c.polygon for c in self.channels])

    @property
    def island_region(self):
        if not self.islands:
            return Polygon()
        return unary_union([i.polygon for i in self.islands])

    @property
    def target_region(self):
        return self.pocket_channel_region.difference(self.island_region)

    @property
    def tool_center_region(self):
        return self.target_region.buffer(-self.tool.radius)

    def feature_depths(self) -> dict[str, float]:
        depths = {p.id: p.depth for p in self.pockets}
        depths.update({c.id: c.depth for c in self.channels})
        return depths

    def to_dict(self) -> dict[str, Any]:
        return {
            "student_id": self.variant.student_id,
            "variant": {
                "suffix": self.variant.suffix,
                "D1": self.variant.d1,
                "D2": self.variant.d2,
                "boundary_style": self.variant.boundary_style,
                "spatial_style": self.variant.spatial_style,
            },
            "stock": self.stock.to_dict(),
            "tool": self.tool.to_dict(),
            "parameters": self.parameters,
            "pockets": [p.to_dict() for p in self.pockets],
            "channels": [c.to_dict() for c in self.channels],
            "islands": [i.to_dict() for i in self.islands],
            "regions": {
                "target_area": _round_float(self.target_region.area),
                "tool_center_area": _round_float(self.tool_center_region.area),
                "target_geojson": mapping(self.target_region),
            },
        }

