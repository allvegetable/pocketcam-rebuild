from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def validate_run(run_dir: str | Path) -> dict[str, Any]:
    root = Path(run_dir)
    manifest_path = root / "manifest.json"
    validation_path = root / "reports" / "validation.json"
    checks: dict[str, Any] = {
        "manifest_exists": {"ok": manifest_path.exists(), "detail": str(manifest_path)},
        "validation_exists": {"ok": validation_path.exists(), "detail": str(validation_path)},
    }
    if not manifest_path.exists() or not validation_path.exists():
        return {"ok": False, "checks": checks}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    validation = json.loads(validation_path.read_text(encoding="utf-8"))
    missing = []
    for rel_path in manifest.get("files", {}).values():
        if not (root / rel_path).exists():
            missing.append(rel_path)
    checks["manifest_files_exist"] = {"ok": not missing, "detail": missing}
    checks["validation_report_ok"] = {"ok": bool(validation.get("ok")), "detail": validation.get("metrics", {})}
    checks["manifest_validation_ok"] = {"ok": bool(manifest.get("validation_ok")), "detail": manifest.get("variant", {})}
    return {"ok": all(c["ok"] for c in checks.values()), "checks": checks}

