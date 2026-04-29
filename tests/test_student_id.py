import pytest

from pocketcam.student_id import representative_student_id, variant_from_student_id


def test_main_student_id_variant():
    variant = variant_from_student_id("50045048")
    assert variant.suffix == "48"
    assert variant.d1 == 1
    assert variant.d2 == 2
    assert variant.boundary_style == "curvilinear"
    assert variant.spatial_style == "chain-linked"


def test_invalid_student_id():
    with pytest.raises(ValueError):
        variant_from_student_id("50A8")


def test_representative_ids_cover_variants():
    for d1 in range(3):
        for d2 in range(3):
            variant = variant_from_student_id(representative_student_id(d1, d2))
            assert (variant.d1, variant.d2) == (d1, d2)

