from interpretation_engine import interpret_d1


def test_interpret_d1_returns_all_twelve_houses_and_nine_planets():
    asc = {"sign_index": 1}
    planets = {
        "Sun": {"sign_index": 2, "sign": "Gemini", "house": 2, "retrograde": False, "nakshatra": {"name": "Mrigashira", "pada": 3}},
        "Moon": {"sign_index": 10, "sign": "Aquarius", "house": 10, "retrograde": False, "nakshatra": {"name": "Shatabhisha", "pada": 1}},
        "Mars": {"sign_index": 3, "sign": "Cancer", "house": 3, "retrograde": False, "nakshatra": {"name": "Pushya", "pada": 2}},
        "Mercury": {"sign_index": 2, "sign": "Gemini", "house": 2, "retrograde": True, "nakshatra": {"name": "Ardra", "pada": 1}},
        "Jupiter": {"sign_index": 4, "sign": "Leo", "house": 4, "retrograde": False, "nakshatra": {"name": "Magha", "pada": 2}},
        "Venus": {"sign_index": 5, "sign": "Virgo", "house": 5, "retrograde": False, "nakshatra": {"name": "Hasta", "pada": 1}},
        "Saturn": {"sign_index": 6, "sign": "Libra", "house": 6, "retrograde": False, "nakshatra": {"name": "Swati", "pada": 4}},
        "Rahu": {"sign_index": 7, "sign": "Scorpio", "house": 7, "retrograde": True, "nakshatra": {"name": "Anuradha", "pada": 2}},
        "Ketu": {"sign_index": 1, "sign": "Taurus", "house": 1, "retrograde": True, "nakshatra": {"name": "Rohini", "pada": 3}},
    }
    result = interpret_d1(asc, planets)
    assert len(result["house_notes"]) == 12
    assert len(result["planetary_notes"]) == 9
    assert result["house_notes"][0]["house"] == 1
    assert result["house_notes"][0]["sign"] == "Taurus"
    assert result["planetary_notes"][3]["planet"] == "Mercury"
    assert "वक्री" in result["planetary_notes"][3]["context"]
    assert result["disclaimer"]
