"""Traditional Parashari dignity, combustion and graha-drishti helpers.

Rules are explicit approximations: dignity uses exaltation/debilitation and
own-sign placements; combustion uses commonly cited mean angular limits.
Rahu/Ketu special aspects are intentionally omitted because traditions differ.
"""
from __future__ import annotations

EXALTATION = {
 "Sun": (0, 10.0), "Moon": (1, 3.0), "Mars": (9, 28.0),
 "Mercury": (5, 15.0), "Jupiter": (3, 5.0), "Venus": (11, 27.0),
 "Saturn": (6, 20.0),
}
DEBILITATION = {
 "Sun": (6, 10.0), "Moon": (7, 3.0), "Mars": (3, 28.0),
 "Mercury": (11, 15.0), "Jupiter": (9, 5.0), "Venus": (5, 27.0),
 "Saturn": (0, 20.0),
}
OWN_SIGNS = {
 "Sun": {4}, "Moon": {3}, "Mars": {0, 7}, "Mercury": {2, 5},
 "Jupiter": {8, 11}, "Venus": {1, 6}, "Saturn": {9, 10},
}
COMBUSTION_LIMITS = {
 "Moon": 12.0, "Mars": 17.0, "Mercury": 14.0,
 "Jupiter": 11.0, "Venus": 10.0, "Saturn": 15.0,
}
SPECIAL_ASPECTS = {"Mars": {4, 7, 8}, "Jupiter": {5, 7, 9}, "Saturn": {3, 7, 10}}
PLANET_KEYS = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")


def angular_distance(a: float, b: float) -> float:
    return abs((float(a) - float(b) + 180.0) % 360.0 - 180.0)


def planet_strength_details(planets: dict) -> dict:
    sun_lon = planets["Sun"]["longitude"]
    details = {}
    for name, p in planets.items():
        sign = int(p["sign_index"])
        degree = float(p["degree"]) + float(p.get("minute", 0)) / 60 + float(p.get("second", 0)) / 3600
        if name not in EXALTATION:
            dignity = "परंपरागत विशेष स्थिति निर्धारित नहीं"
        elif sign == EXALTATION[name][0]:
            dignity = "उच्च राशि"
        elif sign == DEBILITATION[name][0]:
            dignity = "नीच राशि"
        elif sign in OWN_SIGNS[name]:
            dignity = "स्वराशि"
        else:
            dignity = "अन्य राशि"

        distance = angular_distance(p["longitude"], sun_lon)
        limit = COMBUSTION_LIMITS.get(name)
        combust = bool(limit is not None and name != "Sun" and distance <= limit)
        details[name] = {
            "dignity": dignity,
            "combust": combust,
            "sun_angular_distance": round(distance, 3),
            "combustion_limit_degrees": limit,
            "retrograde": bool(p.get("retrograde")),
            "notes": (
                "उच्च/नीच और स्वराशि पारंपरिक राशि-आधारित संकेत हैं; पूर्ण षड्बल नहीं।"
                if name in EXALTATION else
                "राहु-केतु के लिए इस मॉड्यूल में उच्च-नीच/अस्त का निर्णय नहीं किया गया।"
            ),
        }
    return details


def calculate_graha_aspects(planets: dict) -> dict:
    """Return sign/whole-sign-house targets for classical seven grahas."""
    result = {}
    for name in PLANET_KEYS:
        source = planets[name]
        source_sign = int(source["sign_index"])
        source_house = int(source["house"])
        offsets = SPECIAL_ASPECTS.get(name, {7})
        aspects = []
        for count in sorted(offsets):
            target_sign = (source_sign + count - 1) % 12
            target_house = ((source_house + count - 2) % 12) + 1
            occupants = sorted(
                other for other, pos in planets.items()
                if other != name and int(pos["sign_index"]) == target_sign
            )
            aspects.append({
                "count_from_planet": count,
                "target_sign_index": target_sign,
                "target_house": target_house,
                "occupied_by": occupants,
            })
        result[name] = aspects
    return result
