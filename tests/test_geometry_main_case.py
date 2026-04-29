from pocketcam.geometry.generate import generate_part_model
from pocketcam.geometry.validate import validate_geometry


def test_main_geometry_validates():
    model = generate_part_model("50045048")
    report = validate_geometry(model)
    assert report["ok"], report
    assert len(model.pockets) == 3
    assert len(model.channels) == 2
    assert len(model.islands) == 2


def test_main_geometry_has_required_depths():
    model = generate_part_model("50045048")
    assert [p.depth for p in model.pockets] == [-4.0, -7.0, -11.0]
    assert [c.depth for c in model.channels] == [-4.0, -7.0]

