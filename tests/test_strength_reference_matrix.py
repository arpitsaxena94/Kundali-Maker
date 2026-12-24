"""Independent reference matrices for dignity, combustion and graha drishti."""
import pytest

from strength_engine import (
    COMBUSTION_LIMITS, DEBILITATION, EXALTATION, OWN_SIGNS,
    calculate_graha_aspects, planet_strength_details,
)

CLASSICAL = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
SPECIAL = {"Mars": (4, 7, 8), "Jupiter": (5, 7, 9), "Saturn": (3, 7, 10)}


def _position(sign, house, longitude):
    return {
        "sign_index": sign, "house": house, "longitude": longitude,
        "degree": longitude % 30, "minute": 0, "second": 0,
        "retrograde": False,
    }


def _chart():
    return {
        name: _position(i, i + 1, i * 30.0 + 1.0)
        for i, name in enumerate((*CLASSICAL, "Rahu", "Ketu"))
    }


@pytest.mark.parametrize("planet", CLASSICAL)
def test_each_classical_planet_exaltation_debilitation_and_own_sign_reference(planet):
    chart = _chart()
    exalt_sign, _ = EXALTATION[planet]
    debil_sign, _ = DEBILITATION[planet]
    chart[planet] = _position(exalt_sign, 1, exalt_sign * 30.0 + 1.0)
    assert planet_strength_details(chart)[planet]["dignity"] == "उच्च राशि"

    chart[planet] = _position(debil_sign, 1, debil_sign * 30.0 + 1.0)
    assert planet_strength_details(chart)[planet]["dignity"] == "नीच राशि"

    own_sign = min(OWN_SIGNS[planet])
    chart[planet] = _position(own_sign, 1, own_sign * 30.0 + 1.0)
    assert planet_strength_details(chart)[planet]["dignity"] == "स्वराशि"


@pytest.mark.parametrize("planet,limit", list(COMBUSTION_LIMITS.items()))
@pytest.mark.parametrize("offset,expected", [(0.0, True), (0.001, False), (0.01, False)])
def test_combustion_threshold_is_inclusive_and_uses_wrapped_longitude(
    planet, limit, offset, expected
):
    chart = _chart()
    chart["Sun"] = _position(0, 1, 359.0)
    chart[planet] = _position(0, 1, (359.0 + limit + offset) % 360.0)
    assert planet_strength_details(chart)[planet]["combust"] is expected


@pytest.mark.parametrize("asc_sign", range(12))
@pytest.mark.parametrize("source_house", range(1, 13))
@pytest.mark.parametrize("planet", CLASSICAL)
def test_graha_drishti_target_sign_and_house_match_whole_sign_reference(
    asc_sign, source_house, planet
):
    chart = _chart()
    source_sign = (asc_sign + source_house - 1) % 12
    chart[planet] = _position(source_sign, source_house, source_sign * 30.0 + 1.0)
    result = calculate_graha_aspects(chart)[planet]
    offsets = SPECIAL.get(planet, (7,))
    assert [item["count_from_planet"] for item in result] == list(offsets)
    for item, count in zip(result, offsets):
        expected_house = ((source_house + count - 2) % 12) + 1
        expected_sign = (source_sign + count - 1) % 12
        assert item["target_house"] == expected_house
        assert item["target_sign_index"] == expected_sign
