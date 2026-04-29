from shapely.geometry import LineString

from pocketcam.geometry.generate import generate_part_model


def test_chain_channels_are_narrow_straight_and_stable():
    model = generate_part_model("50045048")
    for channel in model.channels:
        assert 8.0 <= channel.width <= 10.0
        assert 14.0 <= channel.exposed_length <= 16.0
        assert LineString(channel.centerline).length == channel.exposed_length
        for pocket_id in channel.connects:
            assert channel.polygon.intersection(model.pocket_by_id(pocket_id).polygon).area > 8.0

