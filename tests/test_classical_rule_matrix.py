"""Exhaustive rule-matrix regressions for selected classical D1 structures.

Expected mappings below are independently stated from the traditional
whole-sign/rashi-lord and Parashari graha-drishti tables. These tests validate
software mapping, not the validity of astrology as a predictive discipline.
"""
from bhavesh_engine import SIGN_LORDS, analyze_bhavesh
from strength_engine import SPECIAL_ASPECTS, PLANET_KEYS, calculate_graha_aspects
from yoga_engine import detect_yogas

SIGNS = (
    "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
    "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces",
)
PLANET_SIGN_LORDS = {
    "Sun": {4}, "Moon": {3}, "Mars": {0, 7}, "Mercury": {2, 5},
    "Jupiter": {8, 11}, "Venus": {1, 6}, "Saturn": {9, 10},
}


def _chart_for_ascendant(asc):
    planets = {}
    for name, sign in zip(
        ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn",
         "Rahu", "Ketu"),
        range(9),
    ):
        planets[name] = {
            "sign_index": sign,
            "sign": SIGNS[sign],
            "house": ((sign - asc) % 12) + 1,
            "retrograde": False,
        }
    strength = {name: {"dignity": "", "combust": False} for name in planets}
    return planets, strength


def test_house_lord_mapping_matrix_covers_all_twelve_ascendants():
    for asc in range(12):
        planets, strength = _chart_for_ascendant(asc)
        result = analyze_bhavesh(
            {"sign_index": asc}, planets, strength, {}
        )
        assert len(result["bhavesh"]) == 12
        for house, row in enumerate(result["bhavesh"], start=1):
            sign = (asc + house - 1) % 12
            assert row["sign"] == SIGNS[sign]
            assert row["lord"] == SIGN_LORDS[sign]
            assert row["owns_houses"] == [
                h for h in range(1, 13)
                if SIGN_LORDS[(asc + h - 1) % 12] == row["lord"]
            ]


def test_graha_drishti_sign_and_house_targets_for_all_source_signs():
    for source_sign in range(12):
        planets = {}
        for idx, name in enumerate(PLANET_KEYS):
            sign = (source_sign + idx) % 12
            planets[name] = {
                "sign_index": sign,
                "house": sign + 1,
                "longitude": sign * 30.0,
            }
        result = calculate_graha_aspects(planets)
        for name in PLANET_KEYS:
            source = planets[name]
            expected_offsets = SPECIAL_ASPECTS.get(name, {7})
            assert {item["count_from_planet"] for item in result[name]} == expected_offsets
            for item in result[name]:
                count = item["count_from_planet"]
                target = (source["sign_index"] + count - 1) % 12
                assert item["target_sign_index"] == target
                assert item["target_house"] == target + 1


def test_pancha_mahapurusha_conditions_for_each_of_five_grahas():
    cases = (
        ("Mars", 9, "Ruchaka Mahapurusha Yoga"),
        ("Mercury", 5, "Bhadra Mahapurusha Yoga"),
        ("Jupiter", 3, "Hamsa Mahapurusha Yoga"),
        ("Venus", 11, "Malavya Mahapurusha Yoga"),
        ("Saturn", 6, "Sasha Mahapurusha Yoga"),
    )
    for planet, dignified_sign, expected_name in cases:
        planets, _ = _chart_for_ascendant(0)
        planets[planet] = {
            "sign_index": dignified_sign,
            "house": 10,
            "sign": SIGNS[dignified_sign],
        }
        names = {item["name"] for item in detect_yogas(
            {"sign_index": 0}, planets
        )}
        assert expected_name in names

        planets[planet]["house"] = 6
        names = {item["name"] for item in detect_yogas(
            {"sign_index": 0}, planets
        )}
        assert expected_name not in names


def test_gaja_kesari_kendra_offsets_are_exhaustive():
    for moon_house in range(1, 13):
        for offset in (0, 3, 6, 9):
            jupiter_house = ((moon_house - 1 + offset) % 12) + 1
            planets, _ = _chart_for_ascendant(0)
            planets["Moon"]["house"] = moon_house
            planets["Jupiter"]["house"] = jupiter_house
            names = {item["name"] for item in detect_yogas(
                {"sign_index": 0}, planets
            )}
            assert "Gaja-Kesari Yoga" in names

        for offset in (1, 2, 4, 5, 7, 8, 10, 11):
            jupiter_house = ((moon_house - 1 + offset) % 12) + 1
            planets, _ = _chart_for_ascendant(0)
            planets["Moon"]["house"] = moon_house
            planets["Jupiter"]["house"] = jupiter_house
            names = {item["name"] for item in detect_yogas(
                {"sign_index": 0}, planets
            )}
            assert "Gaja-Kesari Yoga" not in names
