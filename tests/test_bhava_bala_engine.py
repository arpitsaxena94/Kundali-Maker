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
