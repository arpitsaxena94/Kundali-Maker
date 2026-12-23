from yoga_engine import detect_yogas


def _position(sign, house):
    return {"sign_index": sign, "house": house}


def _chart():
    return {
        "Sun": _position(0, 1), "Moon": _position(1, 2),
        "Mars": _position(2, 3), "Mercury": _position(0, 1),
        "Jupiter": _position(4, 5), "Venus": _position(6, 7),
        "Saturn": _position(8, 9), "Rahu": _position(9, 10),
        "Ketu": _position(3, 4),
    }


def test_detects_budha_aditya_from_same_sign():
    names = {item["name"] for item in detect_yogas({"sign_index": 0}, _chart())}
    assert "Budha-Aditya Yoga" in names


def test_detects_gaja_kesari_when_jupiter_is_kendra_from_moon():
    planets = _chart()
    planets["Jupiter"] = _position(4, 6)  # 5th from Moon house 2
    names = {item["name"] for item in detect_yogas({"sign_index": 0}, planets)}
    assert "Gaja-Kesari Yoga" not in names
    planets["Jupiter"] = _position(3, 5)  # 4th from Moon house 2
    names = {item["name"] for item in detect_yogas({"sign_index": 0}, planets)}
    assert "Gaja-Kesari Yoga" in names


def test_detects_pancha_mahapurusha_only_in_kendra_with_dignity():
    planets = _chart()
    planets["Mars"] = _position(9, 10)  # exalted Capricorn in 10th
    names = {item["name"] for item in detect_yogas({"sign_index": 0}, planets)}
    assert "Ruchaka Mahapurusha Yoga" in names
    planets["Mars"] = _position(9, 6)
    names = {item["name"] for item in detect_yogas({"sign_index": 0}, planets)}
    assert "Ruchaka Mahapurusha Yoga" not in names


def test_no_yoga_when_basic_conditions_are_absent():
    planets = _chart()
    planets["Mercury"] = _position(5, 6)
    planets["Jupiter"] = _position(7, 8)
    planets["Moon"] = _position(1, 2)
    planets["Mars"] = _position(2, 3)
    names = {item["name"] for item in detect_yogas({"sign_index": 0}, planets)}
    assert "Budha-Aditya Yoga" not in names
    assert "Chandra-Mangala Yoga" not in names
