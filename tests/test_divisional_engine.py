import pytest

from divisional_engine import divisional_sign


@pytest.mark.parametrize(("longitude","division","offset","expected"), [
    (0, 7, 6, "Aries"),
    (30, 7, 6, "Scorpio"),
    (0, 10, 8, "Aries"),
    (30, 10, 8, "Capricorn"),
    (60, 10, 8, "Libra"),
])
def test_parashari_divisional_start_signs(longitude, division, offset, expected):
    assert divisional_sign(longitude, division, offset)["sign"] == expected


def test_d10_part_boundary_advances_divisional_sign():
    assert divisional_sign(3.0, 10, 8)["sign"] == "Taurus"


def test_d7_part_boundary_advances_divisional_sign():
    assert divisional_sign(30.0 / 7.0, 7, 6)["sign"] == "Taurus"


def test_divisional_degree_is_scaled_within_part():
    result = divisional_sign(1.5, 10, 8)
    assert result["degree"] == pytest.approx(15.0)


def test_unsupported_division_rejected():
    with pytest.raises(ValueError):
        divisional_sign(0, 5, 0)
