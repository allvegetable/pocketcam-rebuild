from __future__ import annotations

from pathlib import Path
from typing import Iterable

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from shapely.geometry import LineString, Polygon

from pocketcam.cam.toolpath import ToolpathPlan
from pocketcam.model import PartModel


def _iter_polys(geom) -> Iterable[Polygon]:
    if geom.is_empty:
        return []
    if isinstance(geom, Polygon):
        return [geom]
    return [p for g in getattr(geom, "geoms", []) for p in _iter_polys(g)]


def _fill_geom(ax, geom, facecolor: str, edgecolor: str, alpha: float, label: str | None = None) -> None:
    first = True
    for poly in _iter_polys(geom):
        x, y = poly.exterior.xy
        ax.fill(x, y, facecolor=facecolor, edgecolor=edgecolor, alpha=alpha, label=label if first else None)
        first = False
        for interior in poly.interiors:
            hx, hy = interior.xy
            ax.fill(hx, hy, facecolor="white", edgecolor=edgecolor, alpha=1.0)


def _setup(ax, title: str, model: PartModel) -> None:
    ax.set_title(title)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlim(-3, model.stock.width + 3)
    ax.set_ylim(-3, model.stock.height + 3)
    ax.set_xlabel("X / mm")
    ax.set_ylabel("Y / mm")
    ax.grid(True, linewidth=0.35, alpha=0.35)


def plot_geometry(model: PartModel, path: Path) -> Path:
    fig, ax = plt.subplots(figsize=(9, 6))
    _setup(ax, "PocketCAM geometry", model)
    _fill_geom(ax, model.stock.polygon, "#f8f8f8", "#111111", 0.2, "stock")
    for pocket in model.pockets:
        _fill_geom(ax, pocket.polygon, "#8ecae6", "#156082", 0.45, pocket.id)
        ax.text(pocket.polygon.centroid.x, pocket.polygon.centroid.y, f"{pocket.id}\n{pocket.depth:g}mm", ha="center", va="center", fontsize=8)
    for channel in model.channels:
        _fill_geom(ax, channel.polygon, "#ffd166", "#9a6700", 0.55, channel.id)
        xs = [p[0] for p in channel.centerline]
        ys = [p[1] for p in channel.centerline]
        ax.plot(xs, ys, "k--", linewidth=1.0)
    for island in model.islands:
        _fill_geom(ax, island.polygon, "#f4a261", "#8c3f16", 0.8, island.id)
        cx, cy = island.polygon.centroid.x, island.polygon.centroid.y
        vx, vy = island.opening_vector
        ax.arrow(cx, cy, vx * 4.5, vy * 4.5, width=0.08, head_width=1.0, color="#7a1e1e")
    ax.legend(loc="upper right", fontsize=8)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=180)
    plt.close(fig)
    return path


def plot_tool_center(model: PartModel, path: Path) -> Path:
    fig, ax = plt.subplots(figsize=(9, 6))
    _setup(ax, "Tool-center accessible region", model)
    _fill_geom(ax, model.target_region, "#d8f3dc", "#2d6a4f", 0.3, "target")
    _fill_geom(ax, model.tool_center_region, "#40916c", "#1b4332", 0.65, "tool center")
    for island in model.islands:
        _fill_geom(ax, island.polygon, "#ffffff", "#8c3f16", 1.0, island.id)
    ax.legend(loc="upper right", fontsize=8)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=180)
    plt.close(fig)
    return path


def plot_toolpath(model: PartModel, plan: ToolpathPlan, path: Path) -> Path:
    fig, ax = plt.subplots(figsize=(9, 6))
    _setup(ax, f"Toolpath {plan.id}", model)
    _fill_geom(ax, model.target_region, "#eeeeee", "#666666", 0.35, "target")
    for op in plan.operations:
        for tool_path in op.paths:
            if len(tool_path) < 2:
                continue
            line = LineString(tool_path)
            x, y = line.xy
            ax.plot(x, y, linewidth=0.65)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=180)
    plt.close(fig)
    return path


def plot_mat(model: PartModel, skeleton: dict, path: Path) -> Path:
    fig, ax = plt.subplots(figsize=(9, 6))
    _setup(ax, "MAT skeleton and narrow throat marks", model)
    _fill_geom(ax, model.tool_center_region, "#edf6f9", "#006d77", 0.55, "tool center")
    nodes = {node["id"]: node for node in skeleton.get("nodes", [])}
    for edge in skeleton.get("edges", []):
        a = nodes.get(edge["source"])
        b = nodes.get(edge["target"])
        if not a or not b:
            continue
        color = "#d00000" if edge.get("narrow_throat") else "#333333"
        ax.plot([a["x"], b["x"]], [a["y"], b["y"]], color=color, linewidth=1.0)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=180)
    plt.close(fig)
    return path

