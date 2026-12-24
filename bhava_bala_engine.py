"""Transparent Bhava Bala indicators, not a classical complete Bhava Bala."""
from __future__ import annotations

import math

SIGNS = ("Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
         "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces")
LORDS = ("Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury",
         "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter")


def _index(value, field: str, minimum: int, maximum: int) -> int:
    try:
        result = int(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{field} must be an integer from {minimum} to {maximum}") from exc
    if result != value or not minimum <= result <= maximum:
        raise ValueError(f"{field} must be an integer from {minimum} to {maximum}")
    return result


def _finite(value, field: str) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be a finite number") from exc
    if not math.isfinite(result):
        raise ValueError(f"{field} must be a finite number")
    return result


def calculate_bhava_bala_indicators(ascendant: dict, planets: dict,
                                    shadbala: dict, ashtakavarga: dict,
                                    aspects: dict) -> dict:
    asc_sign = _index(ascendant.get("sign_index"), "ascendant sign index", 0, 11)
    sav = ashtakavarga["sarvashtakavarga"]["by_house"]
    if len(sav) != 12:
        raise ValueError("Sarvashtakavarga must contain exactly 12 houses")
    rows = []
    for house in range(1, 13):
        sign_index = (asc_sign + house - 1) % 12
        lord = LORDS[sign_index]
        occupants = sorted(name for name, p in planets.items()
                           if _index(p.get("sign_index"), f"{name} sign index", 0, 11) == sign_index)
        received = []
        for source, aspect_rows in aspects.items():
            for aspect in aspect_rows:
                target_house = _index(aspect.get("target_house"), f"{source} target house", 1, 12)
                if target_house == house:
                    received.append(source)
        lord_score = _finite(shadbala["by_planet"][lord]["partial_total"], f"{lord} partial strength")
        sav_bindus = _index(sav[house - 1].get("bindus"), f"house {house} SAV bindus", 0, 1000)
        # Keep factors separate: no arbitrary composite Bhava Bala is presented.
        rows.append({
            "house": house, "sign": SIGNS[sign_index], "sign_index": sign_index,
            "lord": lord, "lord_partial_strength": lord_score,
            "sav_bindus": sav_bindus, "occupants": occupants,
            "aspected_by": sorted(set(received)),
            "note": "भावेश का प्रारंभिक ग्रह-बल, SAV bindus, स्थित ग्रह और दृष्टि अलग-अलग संकेत हैं; इन्हें जोड़कर शास्त्रीय भावबल नहीं बनाया गया है।",
        })
    return {
        "method": "House-wise diagnostic indicators using whole-sign houses",
        "houses": rows,
        "disclaimer": "यह पूर्ण पारंपरिक Bhava Bala नहीं है। भाव-मध्य/भाव-संधि, पूर्ण Shadbala, दृष्टि-बल और अन्य घटक शामिल नहीं हैं।",
    }
