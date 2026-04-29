from pocketcam.geometry.generate import generate_part_model


def test_islands_are_inside_parent_and_nonconvex():
    model = generate_part_model("50045048")
    for island in model.islands:
        parent = model.pocket_by_id(island.parent_pocket_id)
        assert parent.polygon.contains(island.polygon)
        hull = island.polygon.convex_hull
        nonconvex_ratio = (hull.area - island.polygon.area) / hull.area
        assert nonconvex_ratio >= 0.035
        assert not any(island.polygon.intersects(channel.polygon) for channel in model.channels)

