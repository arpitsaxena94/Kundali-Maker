from bhava_bala_engine import calculate_bhava_bala_indicators


def test_bhava_bala_returns_twelve_separate_house_factors():
    asc = {"sign_index": 0}
    planets = {
        "Sun": {"sign_index": 0, "house": 1},
        "Moon": {"sign_index": 1, "house": 2},
    }
    shadbala = {"by_planet": {
        name: {"partial_total": 20.0}
        for name in ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
    }}
    ashtakavarga = {"sarvashtakavarga": {"by_house": [
        {"bindus": i % 9} for i in range(1, 13)
    ]}}
    aspects = {"Mars": [{"target_house": 4}], "Jupiter": [{"target_house": 9}]}
    result = calculate_bhava_bala_indicators(asc, planets, shadbala, ashtakavarga, aspects)
    assert len(result["houses"]) == 12
    assert result["houses"][0]["lord"] == "Mars"
    assert result["houses"][0]["occupants"] == ["Sun"]
    assert result["houses"][3]["aspected_by"] == ["Mars"]
    assert "पूर्ण पारंपरिक" in result["disclaimer"]


import pytest


@pytest.mark.parametrize("asc_sign", range(12))
def test_bhava_lordship_rotates_correctly_for_all_twelve_ascendants(asc_sign):
    lords = ("Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury",
             "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter")
    asc = {"sign_index": asc_sign}
    planets = {}
    shadbala = {"by_planet": {
        name: {"partial_total": float(i + 1)}
        for i, name in enumerate(("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"))
    }}
    sav = {"sarvashtakavarga": {"by_house": [{"bindus": 20 + h} for h in range(12)]}}
    result = calculate_bhava_bala_indicators(asc, planets, shadbala, sav, {})
    assert [row["lord"] for row in result["houses"]] == [
        lords[(asc_sign + house) % 12] for house in range(12)
    ]


def test_bhava_indicators_keep_lord_strength_sav_occupants_and_aspects_separate():
    asc = {"sign_index": 0}
    planets = {"Sun": {"sign_index": 0, "house": 1},
               "Mars": {"sign_index": 3, "house": 4}}
    shadbala = {"by_planet": {
        name: {"partial_total": float(i * 10)}
        for i, name in enumerate(("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"))
    }}
    sav = {"sarvashtakavarga": {"by_house": [{"bindus": 25 + h} for h in range(12)]}}
    aspects = {"Mars": [{"target_house": 1}, {"target_house": 1}],
               "Jupiter": [{"target_house": 10}]}
    result = calculate_bhava_bala_indicators(asc, planets, shadbala, sav, aspects)
    first = result["houses"][0]
    assert first["lord"] == "Mars"
    assert first["lord_partial_strength"] == 20.0
    assert first["sav_bindus"] == 25
    assert first["occupants"] == ["Sun"]
    assert first["aspected_by"] == ["Mars"]
    assert "score" not in first and "total" not in first
