"""Reference regressions for the explicitly partial Shadbala indicators."""
import math
import pytest

from shadbala_engine import (
    EXALTATION, NATURAL, angular_distance, calculate_shadbala_indicators,
)

NAMES = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")


def _chart(moon=180.0, sun=0.0):
    return {
        name: {"longitude": (i * 37.0 + 11.0) % 360.0, "retrograde": False}
        for i, name in enumerate(NAMES)
    } | {
        "Sun": {"longitude": sun, "retrograde": False},
        "Moon": {"longitude": moon, "retrograde": False},
    }


@pytest.mark.parametrize("a,b,expected", [
    (359.0, 1.0, 2.0), (1.0, 359.0, 2.0),
    (0.0, 180.0, 180.0), (10.0, 10.0, 0.0),
])
def test_angular_distance_uses_shortest_circular_arc(a, b, expected):
    assert angular_distance(a, b) == pytest.approx(expected)


@pytest.mark.parametrize("planet", NAMES)
def test_uchcha_bala_is_zero_at_debilitation_and_sixty_at_exaltation(planet):
    sign, degree = EXALTATION[planet]
    exalt = sign * 30.0 + degree
    debilitated = (exalt + 180.0) % 360.0
    chart = _chart()
    chart[planet]["longitude"] = exalt
    high = calculate_shadbala_indicators(chart, 0.0, 90.0)["by_planet"][planet]["components"]["uchcha_bala"]
    chart[planet]["longitude"] = debilitated
    low = calculate_shadbala_indicators(chart, 0.0, 90.0)["by_planet"][planet]["components"]["uchcha_bala"]
    assert high == pytest.approx(60.0)
    assert low == pytest.approx(0.0)


@pytest.mark.parametrize("planet,angle", [
    ("Sun", "MC"), ("Mars", "MC"), ("Moon", "IC"), ("Venus", "IC"),
    ("Jupiter", "ASC"), ("Mercury", "ASC"), ("Saturn", "DSC"),
])
def test_geometric_dig_bala_is_maximum_at_declared_ideal_angle(planet, angle):
    angles = {"ASC": 0.0, "DSC": 180.0, "MC": 90.0, "IC": 270.0}
    chart = _chart()
    chart[planet]["longitude"] = angles[angle]
    result = calculate_shadbala_indicators(chart, 0.0, 90.0)
    assert result["by_planet"][planet]["components"]["dig_bala_geometric"] == pytest.approx(60.0)
    assert result["by_planet"][planet]["dig_bala_ideal_point"] == angle


def test_paksha_phase_estimate_reaches_expected_new_and_full_moon_limits():
    new_moon = calculate_shadbala_indicators(_chart(moon=0.0), 0.0, 90.0)["by_planet"]
    full_moon = calculate_shadbala_indicators(_chart(moon=180.0), 0.0, 90.0)["by_planet"]
    assert new_moon["Moon"]["components"]["paksha_bala_phase_estimate"] == 0.0
    assert new_moon["Sun"]["components"]["paksha_bala_phase_estimate"] == 60.0
    assert full_moon["Moon"]["components"]["paksha_bala_phase_estimate"] == 60.0
    assert full_moon["Sun"]["components"]["paksha_bala_phase_estimate"] == 0.0


def test_paksha_bala_is_complementary_and_midpoint_is_equal():
    planets = _chart(moon=90.0)
    result = calculate_shadbala_indicators(planets, 0.0, 90.0)["by_planet"]
    for name in ("Moon", "Jupiter", "Venus", "Mercury"):
        assert result[name]["components"]["paksha_bala_phase_estimate"] == 30.0
    for name in ("Sun", "Mars", "Saturn"):
        assert result[name]["components"]["paksha_bala_phase_estimate"] == 30.0


def test_natural_bala_values_are_exposed_without_recalculation():
    result = calculate_shadbala_indicators(_chart(), 0.0, 90.0)["by_planet"]
    for name, expected in NATURAL.items():
        assert result[name]["components"]["naisargika_bala"] == expected


def test_partial_scope_is_explicit_and_never_claimed_as_complete_shadbala():
    result = calculate_shadbala_indicators(_chart(), 0.0, 90.0)
    assert "not complete classical Shadbala" in result["method"]
    assert len(result["omitted_components"]) == 4


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf"), "not-a-number"])
def test_angular_distance_rejects_non_finite_or_invalid_angles(bad):
    with pytest.raises(ValueError, match="finite angle"):
        angular_distance(bad, 0.0)


@pytest.mark.parametrize("field", ["ascendant", "mc", "planet"])
def test_shadbala_rejects_non_finite_required_longitudes(field):
    chart = _chart()
    asc, mc = 0.0, 90.0
    if field == "ascendant":
        asc = float("nan")
    elif field == "mc":
        mc = float("inf")
    else:
        chart["Mars"]["longitude"] = float("-inf")
    with pytest.raises(ValueError, match="finite angle"):
        calculate_shadbala_indicators(chart, asc, mc)
