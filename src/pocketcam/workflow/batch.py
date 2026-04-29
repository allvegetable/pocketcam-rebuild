from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from pocketcam.student_id import representative_student_id

from .run import run_project


def student_ids_for_mode(mode: str) -> list[str]:
    if mode == "variants9":
        return [representative_student_id(d1, d2) for d1 in range(3) for d2 in range(3)]
    if mode == "suffix100":
        return [f"500450{suffix:02d}" for suffix in range(100)]
    raise ValueError("mode must be variants9 or suffix100")


def run_batch(mode: str, out_dir: str | Path) -> dict[str, Any]:
    root = Path(out_dir)
    root.mkdir(parents=True, exist_ok=True)
    rows = []
    failures = []
    for sid in student_ids_for_mode(mode):
        run_root = root / sid
        try:
            result = run_project(sid, run_root, make_plots=False)
            row = {
                "student_id": sid,
                "ok": result["ok"],
                "D1": result["manifest"]["variant"]["D1"],
                "D2": result["manifest"]["variant"]["D2"],
                "time_improvement": result["validation"]["metrics"]["time_improvement"],
            }
        except Exception as exc:  # batch should record failures and continue
            row = {"student_id": sid, "ok": False, "D1": "", "D2": "", "time_improvement": "", "error": str(exc)}
            failures.append(row)
        rows.append(row)
    summary = root / "summary.csv"
    with summary.open("w", newline="", encoding="utf-8") as handle:
        fieldnames = ["student_id", "ok", "D1", "D2", "time_improvement", "error"]
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})
    return {"ok": not failures, "mode": mode, "count": len(rows), "failures": failures, "summary": str(summary)}

