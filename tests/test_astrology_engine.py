import pytest

from astrology_engine import (
    ChartInputError,
    nakshatra_position,
    parse_birth_datetime,
    whole_sign_house,
    zodiac_position,
)


def test_zodiac_position_wraps_longitude():
    position = zodiac_position(390)
    assert position["sign"] == "Taurus"
    assert position["longitude"] == 30.0
    assert position["degree"] == 0
    assert position["sign_lord"] == "Venus"


def test_whole_sign_house_wraps_from_ascendant():
    assert whole_sign_house(0, 10) == 3
    assert whole_sign_house(10, 10) == 1


def test_birth_datetime_converts_offset_to_utc():
    value = parse_birth_datetime("2001-08-14T05:30:00+05:30")
    assert value.isoformat() == "2001-08-14T00:00:00+00:00"


@pytest.mark.parametrize("value", [
    "2001-08-14T05:30:00",
    "not-a-date",
    "",
])
def test_birth_datetime_requires_valid_timezone_aware_iso(value):
    with pytest.raises(ChartInputError):
        parse_birth_datetime(value)


def test_nakshatra_zero_longitude_is_ashwini_first_pada():
    result = nakshatra_position(0)
    assert result["name"] == "Ashwini"
    assert result["number"] == 1
    assert result["pada"] == 1
    assert result["lord"] == "Ketu"
    assert result["lord_years"] == 7


def test_exact_nakshatra_boundary_advances_to_next_nakshatra():
    result = nakshatra_position(360 / 27)
    assert result["name"] == "Bharani"
    assert result["number"] == 2
    assert result["pada"] == 1
    assert result["lord"] == "Venus"


def test_exact_pada_boundary_advances_pada():
    result = nakshatra_position(360 / 27 / 4)
    assert result["name"] == "Ashwini"
    assert result["pada"] == 2


def test_last_pada_and_360_degree_wrap():
    assert nakshatra_position(360 - 0.000001)["name"] == "Revati"
    assert nakshatra_position(360 - 0.000001)["pada"] == 4
    wrapped = nakshatra_position(360)
    assert wrapped["name"] == "Ashwini"
    assert wrapped["pada"] == 1


@pytest.mark.parametrize(("longitude", "expected"), [
    (0, "Ketu"),
    (360 / 27, "Venus"),
    (2 * 360 / 27, "Sun"),
    (26 * 360 / 27, "Mercury"),
])
def test_nakshatra_lord_follows_vimshottari_cycle(longitude, expected):
    assert nakshatra_position(longitude)["lord"] == expected
