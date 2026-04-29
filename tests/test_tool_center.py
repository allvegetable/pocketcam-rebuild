from pocketcam.geometry.generate import generate_part_model


def test_tool_center_region_is_connected_for_chain_case():
    model = generate_part_model("50045048")
    region = model.tool_center_region
    assert not region.is_empty
    assert len(getattr(region, "geoms", [region])) == 1

