"""Pinned Swiss Ephemeris/Lahiri regression fixture.

These values are a reproducibility baseline for the installed pyswisseph
engine, not an independent certification of astrological conventions.
Reference input: 2001-08-14 05:30 IST, Mumbai (19.0760 N, 72.8777 E).
"""
import pytest
import swisseph as swe

from astrology_engine import calculate_chart


BIRTH = "2001-08-14T05:30:00+05:30"
LATITUDE = 19.0760
LONGITUDE = 72.8777


@pytest.fixture(scope="module")
def chart():
    return calculate_chart(BIRTH, LATITUDE, LONGITUDE)


@pytest.mark.parametrize(("planet", "expected_longitude"), [
    ("Sun", 117.405186),
    ("Moon", 47.783330),
    ("Mars", 235.343379),
    ("Mercury", 125.725128),
    ("Jupiter", 72.828449),
    ("Venus", 80.591318),
    ("Saturn", 49.404019),
    ("Rahu", 69.895641),
])
def test_lahiri_sidereal_planetary_longitudes_match_pinned_fixture(
    chart, planet, expected_longitude
):
    assert chart["planets"][planet]["longitude"] == pytest.approx(
        expected_longitude, abs=0.0001
    )


def test_ascendant_matches_pinned_sidereal_fixture(chart):
    assert chart["ascendant"]["longitude"] == pytest.approx(
        105.466290, abs=0.0001
    )


def test_ayanamsha_mode_is_lahiri_and_expected_for_reference_epoch():
    # Swiss Ephemeris Lahiri ayanamsha at 2001-08-14 00:00 UTC.
    jd_ut = swe.julday(2001, 8, 14, 0.0)
    swe.set_sid_mode(swe.SIDM_LAHIRI)
    assert swe.get_ayanamsa_ut(jd_ut) == pytest.approx(
        23.879676, abs=0.0001
    )


def test_rahu_ketu_are_exactly_opposite_in_chart(chart):
    rahu = chart["planets"]["Rahu"]["longitude"]
    ketu = chart["planets"]["Ketu"]["longitude"]
    assert (ketu - rahu) % 360.0 == pytest.approx(180.0, abs=1e-8)


def test_mean_node_is_used_for_rahu():
    jd_ut = swe.julday(2001, 8, 14, 0.0)
    swe.set_sid_mode(swe.SIDM_LAHIRI)
    expected, _ = swe.calc_ut(
        jd_ut,
        swe.MEAN_NODE,
        swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED,
    )
    # Regression guard against accidentally switching to the true node.
    true_node, _ = swe.calc_ut(
        jd_ut,
        swe.TRUE_NODE,
        swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED,
    )
    assert chart_longitude_from_reference(expected[0]) == pytest.approx(
        69.895641, abs=0.0001
    )
    assert abs((expected[0] - true_node[0] + 180.0) % 360.0 - 180.0) > 0.001


def chart_longitude_from_reference(value):
    return value % 360.0
