from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from pocketcam.cam.toolpath import ToolpathPlan
from pocketcam.model import PartModel


def write_gcode(model: PartModel, plan: ToolpathPlan, path: Path) -> Path:
    lines = [
        "%",
        f"(PocketCAM {plan.id} for student {model.variant.student_id})",
        "G21",
        "G90",
        "G17",
        "T1 M6",
        "S8000 M3",
        f"G0 Z{5.0:.3f}",
    ]
    for op in plan.operations:
        lines.append(f"({op.id} {op.kind} depth={op.depth:.3f})")
        for tool_path in op.paths:
            if len(tool_path) < 2:
                continue
            x0, y0 = tool_path[0]
            lines.append(f"G0 Z{op.safe_z:.3f}")
            lines.append(f"G0 X{x0:.4f} Y{y0:.4f}")
            lines.append(f"G1 Z{op.depth:.4f} F{op.feed_plunge:.1f}")
            lines.append(f"F{op.feed_cut:.1f}")
            for x, y in tool_path[1:]:
                lines.append(f"G1 X{x:.4f} Y{y:.4f}")
            lines.append(f"G0 Z{op.safe_z:.3f}")
    lines.extend(["M5", "G0 X0.0000 Y0.0000", "M30", "%"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


WORD_RE = re.compile(r"([XYZF])(-?\d+(?:\.\d+)?)")


def validate_gcode(model: PartModel, path: Path) -> dict[str, Any]:
    checks: dict[str, Any] = {
        "exists": {"ok": path.exists(), "detail": str(path)},
        "xy_bounds": {"ok": True, "detail": None},
        "z_bounds": {"ok": True, "detail": None},
        "has_program_end": {"ok": False, "detail": None},
    }
    if not path.exists():
        return {"ok": False, "checks": checks}
    min_z = min([p.depth for p in model.pockets] + [c.depth for c in model.channels] + [0.0])
    max_x, max_y = model.stock.width, model.stock.height
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip() == "M30":
            checks["has_program_end"] = {"ok": True, "detail": "M30"}
        words = {m.group(1): float(m.group(2)) for m in WORD_RE.finditer(line)}
        if "X" in words and not (0.0 <= words["X"] <= max_x):
            checks["xy_bounds"] = {"ok": False, "detail": line}
        if "Y" in words and not (0.0 <= words["Y"] <= max_y):
            checks["xy_bounds"] = {"ok": False, "detail": line}
        if "Z" in words and not (min_z <= words["Z"] <= 10.0):
            checks["z_bounds"] = {"ok": False, "detail": line}
    return {"ok": all(c["ok"] for c in checks.values()), "checks": checks}

