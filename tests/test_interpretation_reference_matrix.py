"""Independent reference matrices for D1 interpretation and selected yoga rules.

Fixtures below encode the classical sign-lord and kendra/dignity tables
independently of the implementation under test.
"""
import pytest

from interpretation_engine import SIGN_LORDS, interpret_d1
from yoga_engine import detect_yogas


REFERENCE_SIGN_LORDS = (
    "Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury",
    "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter",
)
SIGNS = (
    "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
    "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces",
)


def _chart():
    planets = {}
    for i, name in enumerate(
        ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu")
    ):
        sign = i
        planets[name] = {
            "sign_index": sign, "sign": SIGNS[sign], "house": (sign % 12) + 1,
            "retrograde": False, "nakshatra": {"name": "", "pada": None},
        }
    return planets


@pytest.mark.parametrize("asc_sign", range(12))
def test_all_144_d1_house_lord_assignments_match_reference_table(asc_sign):
    result = interpret_d1({"sign_index": asc_sign}, _chart())
    actual = [row["lord"] for row in result["house_notes"]]
    expected = [
        REFERENCE_SIGN_LORDS[(asc_sign + house - 1) % 12]
        for house in range(1, 13)
    ]
    assert actual == expected
    assert [row["sign"] for row in result["house_notes"]] == [
        SIGNS[(asc_sign + house - 1) % 12] for house in range(1, 13)
    ]


@pytest.mark.parametrize(
    "planet,sign,house,yoga",
    [
        ("Mars", 9, 10, "Ruchaka Mahapurusha Yoga"),
        ("Mercury", 5, 1, "Bhadra Mahapurusha Yoga"),
        ("Jupiter", 3, 7, "Hamsa Mahapurusha Yoga"),
        ("Venus", 11, 4, "Malavya Mahapurusha Yoga"),
        ("Saturn", 6, 10, "Sasha Mahapurusha Yoga"),
        ("Mars", 0, 7, "Ruchaka Mahapurusha Yoga"),
        ("Mercury", 2, 4, "Bhadra Mahapurusha Yoga"),
        ("Jupiter", 11, 1, "Hamsa Mahapurusha Yoga"),
        ("Venus", 6, 7, "Malavya Mahapurusha Yoga"),
        ("Saturn", 9, 1, "Sasha Mahapurusha Yoga"),
    ],
)
def test_each_pancha_mahapurusha_yoga_own_or_exalted_sign_in_kendra(
    planet, sign, house, yoga
):
    planets = _chart()
    planets[planet] = {"sign_index": sign, "house": house}
    names = {item["name"] for item in detect_yogas({"sign_index": 0}, planets)}
    assert yoga in names


@pytest.mark.parametrize("house", [2, 3, 5, 6, 8, 9, 11, 12])
def test_pancha_mahapurusha_yoga_is_not_reported_outside_kendra(house):
    planets = _chart()
    planets["Mars"] = {"sign_index": 9, "house": house}
    names = {item["name"] for item in detect_yogas({"sign_index": 0}, planets)}
    assert "Ruchaka Mahapurusha Yoga" not in names


def test_dharma_karmadhipati_conjunction_uses_ninth_and_tenth_lords():
    planets = _chart()
    # Aries ascendant: Jupiter rules 9th, Saturn rules 10th.
    planets["Jupiter"] = {"sign_index": 4, "house": 5}
    planets["Saturn"] = {"sign_index": 4, "house": 5}
    names = {item["name"] for item in detect_yogas({"sign_index": 0}, planets)}
    assert "Dharma-Karmadhipati Yoga" in names

    planets["Saturn"] = {"sign_index": 5, "house": 6}
    names = {item["name"] for item in detect_yogas({"sign_index": 0}, planets)}
    assert "Dharma-Karmadhipati Yoga" not in names
