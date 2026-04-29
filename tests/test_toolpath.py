from pocketcam.cam.toolpath import estimate_plan_metrics, generate_toolpath_plan, validate_toolpath
from pocketcam.geometry.generate import generate_part_model


def test_baseline_and_optimized_toolpaths_validate():
    model = generate_part_model("50045048")
    baseline = generate_toolpath_plan(model, optimized=False)
    optimized = generate_toolpath_plan(model, optimized=True)
    assert validate_toolpath(model, baseline)["ok"]
    assert validate_toolpath(model, optimized)["ok"]
    assert any(op.id == "island_recess_clear_I1" for op in baseline.operations)
    assert any(op.id == "island_recess_clear_I2" for op in baseline.operations)


def test_optimized_time_improves_by_ten_percent():
    model = generate_part_model("50045048")
    baseline = generate_toolpath_plan(model, optimized=False)
    optimized = generate_toolpath_plan(model, optimized=True)
    base_time = estimate_plan_metrics(baseline)["estimated_time_min"]
    opt_time = estimate_plan_metrics(optimized)["estimated_time_min"]
    assert (base_time - opt_time) / base_time >= 0.10

