import pytest

from astrology_engine import (
    ChartInputError,
    parse_birth_datetime,
    whole_sign_house,
    zodiac_position,
)


def test_zodiac_position_wraps_longitude():
    position = zodiac_position(390)
    assert position["sign"] == "Taurus"
    assert position["longitude"] == 30.0
    assert position["degree"] == 0


def test_whole_sign_house_wraps_from_ascendant():
    assert whole_sign_house(0, 10) == 3
    assert whole_sign_house(10, 10) == 1


def test_birth_datetime_converts_offset_to_utc():
    value = parse_birth_datetime("1994-06-01T05:30:00+05:30")
    assert value.isoformat() == "1994-06-01T00:00:00+00:00"


@pytest.mark.parametrize("value", [
    "1994-06-01T05:30:00",
    "not-a-date",
    "",
])
def test_birth_datetime_requires_valid_timezone_aware_iso(value):
    with pytest.raises(ChartInputError):
        parse_birth_datetime(value)
