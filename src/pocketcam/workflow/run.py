from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from pocketcam.cam.mat import build_medial_axis
from pocketcam.cam.toolpath import estimate_plan_metrics, generate_toolpath_plan, validate_toolpath
from pocketcam.export.dxf import write_dxf, write_solidworks_parameters
from pocketcam.export.gcode import validate_gcode, write_gcode
from pocketcam.export.plots import plot_geometry, plot_mat, plot_tool_center, plot_toolpath
from pocketcam.geometry.generate import generate_part_model
from pocketcam.geometry.validate import validate_geometry
from pocketcam.model import PartModel


def _json_default(value):
    if hasattr(value, "to_dict"):
        return value.to_dict()
    raise TypeError(f"{type(value).__name__} is not JSON serializable")


def _write_json(path: Path, data: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, default=_json_default) + "\n", encoding="utf-8")
    return path


def _rel(base: Path, path: Path) -> str:
    return path.relative_to(base).as_posix()


def _write_metrics(path: Path, baseline_metrics: dict[str, float], optimized_metrics: dict[str, float]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    base_time = baseline_metrics["estimated_time_min"]
    opt_time = optimized_metrics["estimated_time_min"]
    improvement = (base_time - opt_time) / base_time if base_time else 0.0
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["plan", "cut_length_mm", "rapid_length_mm", "plunge_count", "estimated_time_min", "time_improvement"])
        writer.writeheader()
        writer.writerow({"plan": "baseline", **baseline_metrics, "time_improvement": 0.0})
        writer.writerow({"plan": "optimized", **optimized_metrics, "time_improvement": round(improvement, 6)})
    return path


def _plot_outputs(model: PartModel, baseline, optimized, skeleton: dict, out_dir: Path, stamp: str) -> dict[str, Path]:
    plots_dir = out_dir / "plots"
    return {
        "geometry": plot_geometry(model, plots_dir / f"geometry_top_{stamp}.png"),
        "tool_center": plot_tool_center(model, plots_dir / f"tool_center_{stamp}.png"),
        "baseline_toolpath": plot_toolpath(model, baseline, plots_dir / f"toolpath_baseline_{stamp}.png"),
        "optimized_toolpath": plot_toolpath(model, optimized, plots_dir / f"toolpath_optimized_{stamp}.png"),
        "mat": plot_mat(model, skeleton, plots_dir / f"mat_skeleton_{stamp}.png"),
    }


def run_project(student_id: str, out_dir: str | Path, make_plots: bool = True) -> dict[str, Any]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    model = generate_part_model(student_id)
    geometry_validation = validate_geometry(model)
    if not geometry_validation["ok"]:
        _write_json(out / "reports" / "validation.json", {"geometry": geometry_validation})
        raise RuntimeError("geometry validation failed; see reports/validation.json")

    baseline = generate_toolpath_plan(model, optimized=False)
    optimized = generate_toolpath_plan(model, optimized=True)
    baseline_validation = validate_toolpath(model, baseline)
    optimized_validation = validate_toolpath(model, optimized)

    skeleton = build_medial_axis(model)

    paths: dict[str, Path] = {}
    paths["cad_dxf"] = write_dxf(model, out / "cad" / "part.dxf")
    paths["solidworks_parameters"] = write_solidworks_parameters(model, out / "cad" / "solidworks_parameters.csv")
    paths["baseline_toolpath"] = _write_json(out / "toolpaths" / "baseline.json", baseline.to_dict())
    paths["optimized_toolpath"] = _write_json(out / "toolpaths" / "optimized.json", optimized.to_dict())
    paths["baseline_gcode"] = write_gcode(model, baseline, out / "gcode" / "baseline.nc")
    paths["optimized_gcode"] = write_gcode(model, optimized, out / "gcode" / "optimized.nc")
    paths["mat_skeleton"] = _write_json(out / "mat" / "skeleton.json", skeleton)

    baseline_gcode_validation = validate_gcode(model, paths["baseline_gcode"])
    optimized_gcode_validation = validate_gcode(model, paths["optimized_gcode"])
    baseline_metrics = estimate_plan_metrics(baseline)
    optimized_metrics = estimate_plan_metrics(optimized)
    paths["metrics"] = _write_metrics(out / "reports" / "metrics.csv", baseline_metrics, optimized_metrics)

    plot_paths: dict[str, Path] = {}
    if make_plots:
        plot_paths = _plot_outputs(model, baseline, optimized, skeleton, out, stamp)
        paths.update({f"plot_{key}": value for key, value in plot_paths.items()})

    improvement = (baseline_metrics["estimated_time_min"] - optimized_metrics["estimated_time_min"]) / baseline_metrics["estimated_time_min"]
    validation = {
        "ok": all(
            [
                geometry_validation["ok"],
                baseline_validation["ok"],
                optimized_validation["ok"],
                baseline_gcode_validation["ok"],
                optimized_gcode_validation["ok"],
                skeleton["edge_count"] > 0,
                len(skeleton["narrow_throats"]) > 0 if model.variant.d2 == 2 else True,
                improvement >= 0.10,
            ]
        ),
        "geometry": geometry_validation,
        "toolpath": {"baseline": baseline_validation, "optimized": optimized_validation},
        "gcode": {"baseline": baseline_gcode_validation, "optimized": optimized_gcode_validation},
        "mat": {
            "ok": skeleton["edge_count"] > 0,
            "node_count": skeleton["node_count"],
            "edge_count": skeleton["edge_count"],
            "narrow_throat_count": len(skeleton["narrow_throats"]),
        },
        "metrics": {
            "baseline": baseline_metrics,
            "optimized": optimized_metrics,
            "time_improvement": round(improvement, 6),
            "optimized_improves_10_percent": improvement >= 0.10,
        },
    }
    paths["validation"] = _write_json(out / "reports" / "validation.json", validation)

    manifest = {
        "student_id": model.variant.student_id,
        "generated_at": stamp,
        "variant": {
            "D1": model.variant.d1,
            "D2": model.variant.d2,
            "boundary_style": model.variant.boundary_style,
            "spatial_style": model.variant.spatial_style,
        },
        "geometry": model.to_dict(),
        "machining": {
            "baseline": baseline.to_dict()["metrics"],
            "optimized": optimized.to_dict()["metrics"],
            "time_improvement": round(improvement, 6),
        },
        "validation_ok": validation["ok"],
        "files": {key: _rel(out, value) for key, value in sorted(paths.items())},
        "plots": {key: _rel(out, value) for key, value in sorted(plot_paths.items())},
    }
    paths["manifest"] = _write_json(out / "manifest.json", manifest)
    return {"ok": validation["ok"], "out": str(out), "manifest": manifest, "validation": validation}

