from strength_engine import calculate_graha_aspects, planet_strength_details


def _p(sign, house, longitude=None, retro=False):
    return {
        "sign_index": sign, "house": house,
        "longitude": float(sign * 30 if longitude is None else longitude),
        "degree": 0, "minute": 0, "second": 0, "retrograde": retro,
    }


def _planets():
    return {
        "Sun": _p(0, 1, 0), "Moon": _p(1, 2, 35),
        "Mars": _p(2, 3, 65), "Mercury": _p(3, 4, 95),
        "Jupiter": _p(4, 5, 125), "Venus": _p(5, 6, 155),
        "Saturn": _p(6, 7, 185), "Rahu": _p(7, 8, 215, True),
        "Ketu": _p(1, 2, 35, True),
    }


def test_exaltation_debilitation_and_own_sign_are_reported():
    planets = _planets()
    planets["Sun"] = _p(0, 1, 5)
    planets["Moon"] = _p(7, 8, 215)
    planets["Mars"] = _p(7, 8, 225)
    result = planet_strength_details(planets)
    assert result["Sun"]["dignity"] == "उच्च राशि"
    assert result["Moon"]["dignity"] == "नीच राशि"
    assert result["Mars"]["dignity"] == "स्वराशि"


def test_combustion_uses_shortest_angular_distance():
    planets = _planets()
    planets["Sun"] = _p(0, 1, 359)
    planets["Mercury"] = _p(0, 1, 2)
    planets["Jupiter"] = _p(4, 5, 125)
    result = planet_strength_details(planets)
    assert result["Mercury"]["combust"] is True
    assert result["Jupiter"]["combust"] is False
    assert result["Mercury"]["sun_angular_distance"] == 3


def test_classical_special_aspects_and_target_house():
    planets = _planets()
    aspects = calculate_graha_aspects(planets)
    mars_targets = {item["count_from_planet"]: item["target_house"] for item in aspects["Mars"]}
    jupiter_targets = {item["count_from_planet"]: item["target_house"] for item in aspects["Jupiter"]}
    saturn_targets = {item["count_from_planet"]: item["target_house"] for item in aspects["Saturn"]}
    sun_targets = {item["count_from_planet"]: item["target_house"] for item in aspects["Sun"]}
    assert mars_targets == {4: 6, 7: 9, 8: 10}
    assert jupiter_targets == {5: 9, 7: 11, 9: 1}
    assert saturn_targets == {3: 9, 7: 1, 10: 4}
    assert sun_targets == {7: 7}


def test_aspect_records_planets_occupying_target_sign():
    planets = _planets()
    aspects = calculate_graha_aspects(planets)
    mars_fourth = next(x for x in aspects["Mars"] if x["count_from_planet"] == 4)
    assert "Venus" in mars_fourth["occupied_by"]



def test_preliminary_shadbala_indicators_are_bounded_and_transparent():
    from shadbala_engine import calculate_shadbala_indicators
    planets = _planets()
    result = calculate_shadbala_indicators(planets, 0.0, 270.0)
    assert set(result["by_planet"]) == {
        "Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"
    }
    for item in result["by_planet"].values():
        assert 0 <= item["components"]["uchcha_bala"] <= 60
        assert 0 <= item["components"]["dig_bala_geometric"] <= 60
        assert 0 <= item["components"]["paksha_bala_phase_estimate"] <= 60
        assert item["partial_total"] == round(sum(item["components"].values()), 2)
    assert "not complete" in result["method"].lower()


def test_geometric_dig_bala_is_maximum_at_ideal_angle_and_zero_opposite():
    from shadbala_engine import calculate_shadbala_indicators
    planets = _planets()
    planets["Jupiter"] = _p(0, 1, 0)
    planets["Saturn"] = _p(0, 1, 180)
    result = calculate_shadbala_indicators(planets, 0, 270)
    assert result["by_planet"]["Jupiter"]["components"]["dig_bala_geometric"] == 60
    assert result["by_planet"]["Saturn"]["components"]["dig_bala_geometric"] == 0


def test_paksha_bala_reaches_benefic_maximum_at_full_moon():
    from shadbala_engine import calculate_shadbala_indicators
    planets = _planets()
    planets["Sun"] = _p(0, 1, 0)
    planets["Moon"] = _p(6, 7, 180)
    result = calculate_shadbala_indicators(planets, 0, 270)
    assert result["by_planet"]["Jupiter"]["components"]["paksha_bala_phase_estimate"] == 60
    assert result["by_planet"]["Mars"]["components"]["paksha_bala_phase_estimate"] == 0


def test_paksha_bala_reaches_malefic_maximum_at_new_moon():
    from shadbala_engine import calculate_shadbala_indicators
    planets = _planets()
    planets["Sun"] = _p(0, 1, 0)
    planets["Moon"] = _p(0, 1, 0)
    result = calculate_shadbala_indicators(planets, 0, 270)
    assert result["by_planet"]["Jupiter"]["components"]["paksha_bala_phase_estimate"] == 0
    assert result["by_planet"]["Mars"]["components"]["paksha_bala_phase_estimate"] == 60
