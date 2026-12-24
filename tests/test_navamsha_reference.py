"""Reference-rule regression tests for Parashari Navamsha (D9)."""
import pytest

from astrology_engine import navamsha_position, whole_sign_house


@pytest.mark.parametrize(("longitude", "expected_sign"), [
    # Movable signs start from themselves; fixed from the 9th; dual from the 5th.
    (0.0, "Aries"),
    (30.0, "Capricorn"),
    (60.0, "Libra"),
    (90.0, "Cancer"),
    (120.0, "Aries"),
    (150.0, "Capricorn"),
    (180.0, "Libra"),
    (210.0, "Cancer"),
    (240.0, "Aries"),
    (270.0, "Capricorn"),
    (300.0, "Libra"),
    (330.0, "Cancer"),
])
def test_navamsha_first_part_starts_by_sign_modality(longitude, expected_sign):
    assert navamsha_position(longitude)["sign"] == expected_sign


@pytest.mark.parametrize(("longitude", "expected_sign", "part_number"), [
    (30.0 / 9.0 - 1e-8, "Aries", 1),
    (30.0 / 9.0, "Taurus", 2),
    (30.0 / 9.0 * 2, "Gemini", 3),
    (30.0 / 9.0 * 8, "Sagittarius", 9),
    (30.0 - 1e-8, "Sagittarius", 9),
    (30.0, "Capricorn", 1),
])
def test_navamsha_boundary_moves_to_next_part(longitude, expected_sign, part_number):
    result = navamsha_position(longitude)
    assert result["sign"] == expected_sign
    assert result["navamsha_number_in_rashi"] == part_number


def test_navamsha_degree_resets_and_scales_inside_each_part():
    result = navamsha_position(30.0 / 9.0 + 1.0)
    assert result["degree"] == pytest.approx(9.0)


@pytest.mark.parametrize(("planet_sign", "ascendant_sign", "expected_house"), [
    (0, 0, 1), (1, 0, 2), (11, 0, 12), (0, 11, 2), (11, 1, 11),
])
def test_whole_sign_house_wraps_correctly(planet_sign, ascendant_sign, expected_house):
    assert whole_sign_house(planet_sign, ascendant_sign) == expected_house
