"""Transparent Bhava Bala indicators, not a classical complete Bhava Bala."""
from __future__ import annotations

SIGNS = ("Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
         "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces")
LORDS = ("Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury",
         "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter")


def calculate_bhava_bala_indicators(ascendant: dict, planets: dict,
                                    shadbala: dict, ashtakavarga: dict,
                                    aspects: dict) -> dict:
    asc_sign = int(ascendant["sign_index"])
    sav = ashtakavarga["sarvashtakavarga"]["by_house"]
    rows = []
    for house in range(1, 13):
        sign_index = (asc_sign + house - 1) % 12
        lord = LORDS[sign_index]
        occupants = sorted(name for name, p in planets.items()
                           if int(p["sign_index"]) == sign_index)
        received = []
        for source, aspect_rows in aspects.items():
            for aspect in aspect_rows:
                if int(aspect["target_house"]) == house:
                    received.append(source)
        lord_score = shadbala["by_planet"][lord]["partial_total"]
        sav_bindus = int(sav[house - 1]["bindus"])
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
