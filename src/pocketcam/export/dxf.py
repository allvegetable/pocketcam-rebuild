from __future__ import annotations

from pathlib import Path

from shapely.geometry import Polygon

from pocketcam.model import PartModel


def _write_pair(lines: list[str], code: int, value) -> None:
    lines.append(str(code))
    lines.append(str(value))


def _add_lwpolyline(lines: list[str], layer: str, coords, closed: bool = True) -> None:
    pts = list(coords)
    if closed and len(pts) > 1 and pts[0] == pts[-1]:
        pts = pts[:-1]
    _write_pair(lines, 0, "LWPOLYLINE")
    _write_pair(lines, 8, layer)
    _write_pair(lines, 90, len(pts))
    _write_pair(lines, 70, 1 if closed else 0)
    for x, y in pts:
        _write_pair(lines, 10, round(float(x), 6))
        _write_pair(lines, 20, round(float(y), 6))


def _add_polygon(lines: list[str], layer: str, polygon: Polygon) -> None:
    _add_lwpolyline(lines, layer, polygon.exterior.coords, closed=True)
    for interior in polygon.interiors:
        _add_lwpolyline(lines, f"{layer}_HOLE", interior.coords, closed=True)


def write_dxf(model: PartModel, path: Path) -> Path:
    lines: list[str] = []
    _write_pair(lines, 0, "SECTION")
    _write_pair(lines, 2, "HEADER")
    _write_pair(lines, 9, "$INSUNITS")
    _write_pair(lines, 70, 4)
    _write_pair(lines, 0, "ENDSEC")
    _write_pair(lines, 0, "SECTION")
    _write_pair(lines, 2, "ENTITIES")
    _add_polygon(lines, "STOCK", model.stock.polygon)
    for pocket in model.pockets:
        _add_polygon(lines, "POCKET", pocket.polygon)
    for channel in model.channels:
        _add_polygon(lines, "CHANNEL", channel.polygon)
    for island in model.islands:
        _add_polygon(lines, "ISLAND", island.polygon)
    _write_pair(lines, 0, "ENDSEC")
    _write_pair(lines, 0, "EOF")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def write_solidworks_parameters(model: PartModel, path: Path) -> Path:
    rows = [
        "name,value,unit",
        f"student_id,{model.variant.student_id},",
        f"D1,{model.variant.d1},",
        f"D2,{model.variant.d2},",
        f"stock_width,{model.stock.width},mm",
        f"stock_height,{model.stock.height},mm",
        f"stock_thickness,{model.stock.thickness},mm",
        f"tool_diameter,{model.tool.diameter},mm",
    ]
    for pocket in model.pockets:
        cx, cy = pocket.polygon.centroid.x, pocket.polygon.centroid.y
        rows.extend(
            [
                f"{pocket.id}_centroid_x,{cx:.4f},mm",
                f"{pocket.id}_centroid_y,{cy:.4f},mm",
                f"{pocket.id}_depth,{pocket.depth:.4f},mm",
                f"{pocket.id}_area,{pocket.polygon.area:.4f},mm2",
            ]
        )
    for channel in model.channels:
        rows.extend(
            [
                f"{channel.id}_width,{channel.width:.4f},mm",
                f"{channel.id}_exposed_length,{channel.exposed_length:.4f},mm",
                f"{channel.id}_depth,{channel.depth:.4f},mm",
            ]
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return path

