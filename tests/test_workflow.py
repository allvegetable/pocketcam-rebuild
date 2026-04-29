from pathlib import Path

from pocketcam.workflow.run import run_project
from pocketcam.workflow.validate_run import validate_run


def test_workflow_generates_required_files(tmp_path: Path):
    out = tmp_path / "50045048"
    result = run_project("50045048", out, make_plots=False)
    assert result["ok"], result["validation"]
    for rel_path in [
        "manifest.json",
        "cad/part.dxf",
        "cad/solidworks_parameters.csv",
        "toolpaths/baseline.json",
        "toolpaths/optimized.json",
        "gcode/baseline.nc",
        "gcode/optimized.nc",
        "mat/skeleton.json",
        "reports/validation.json",
        "reports/metrics.csv",
    ]:
        assert (out / rel_path).exists()
    assert validate_run(out)["ok"]

