"""Traditional Parashari dignity, combustion and graha-drishti helpers.

Rules are explicit approximations: dignity uses exaltation/debilitation and
own-sign placements; combustion uses commonly cited mean angular limits.
Rahu/Ketu special aspects are intentionally omitted because traditions differ.
"""
from __future__ import annotations

import math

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


def _finite_number(value: float, field: str) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be a finite number") from exc
    if not math.isfinite(result):
        raise ValueError(f"{field} must be a finite number")
    return result


def _position_index(value, field: str, minimum: int, maximum: int) -> int:
    try:
        result = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be an integer from {minimum} to {maximum}") from exc
    if result != value or not minimum <= result <= maximum:
        raise ValueError(f"{field} must be an integer from {minimum} to {maximum}")
    return result


def angular_distance(a: float, b: float) -> float:
    a = _finite_number(a, "first longitude")
    b = _finite_number(b, "second longitude")
    return abs((a - b + 180.0) % 360.0 - 180.0)


def planet_strength_details(planets: dict) -> dict:
    if "Sun" not in planets:
        raise ValueError("Sun position is required for combustion calculations")
    sun_lon = _finite_number(planets["Sun"].get("longitude"), "Sun longitude")
    details = {}
    for name, p in planets.items():
        sign = _position_index(p.get("sign_index"), f"{name} sign index", 0, 11)
        longitude = _finite_number(p.get("longitude"), f"{name} longitude")
        degree = (_finite_number(p.get("degree", 0), f"{name} degree") +
                  _finite_number(p.get("minute", 0), f"{name} minute") / 60 +
                  _finite_number(p.get("second", 0), f"{name} second") / 3600)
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

        distance = angular_distance(longitude, sun_lon)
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
        source_sign = _position_index(source.get("sign_index"), f"{name} sign index", 0, 11)
        source_house = _position_index(source.get("house"), f"{name} house", 1, 12)
        offsets = SPECIAL_ASPECTS.get(name, {7})
        aspects = []
        for count in sorted(offsets):
            target_sign = (source_sign + count - 1) % 12
            target_house = ((source_house + count - 2) % 12) + 1
            occupants = sorted(
                other for other, pos in planets.items()
                if other != name and _position_index(pos.get("sign_index"), f"{other} sign index", 0, 11) == target_sign
            )
            aspects.append({
                "count_from_planet": count,
                "target_sign_index": target_sign,
                "target_house": target_house,
                "occupied_by": occupants,
            })
        result[name] = aspects
    return result


# Classical Parashari naisargika (natural) relationship table for the seven
# visible planets. Rahu/Ketu are deliberately excluded from this scheme.
NATURAL_FRIENDS = {
    "Sun": {"Moon", "Mars", "Jupiter"},
    "Moon": {"Sun", "Mercury"},
    "Mars": {"Sun", "Moon", "Jupiter"},
    "Mercury": {"Sun", "Venus"},
    "Jupiter": {"Sun", "Moon", "Mars"},
    "Venus": {"Mercury", "Saturn"},
    "Saturn": {"Mercury", "Venus"},
}
NATURAL_ENEMIES = {
    "Sun": {"Venus", "Saturn"},
    "Moon": set(),
    "Mars": {"Mercury"},
    "Mercury": {"Moon"},
    "Jupiter": {"Mercury", "Venus"},
    "Venus": {"Sun", "Moon"},
    "Saturn": {"Sun", "Moon", "Mars"},
}
TEMPORARY_FRIEND_OFFSETS = {2, 3, 4, 10, 11, 12}


def calculate_graha_friendships(planets: dict) -> dict:
    """Calculate natural, temporary and five-fold relationships by sign.

    This implements the commonly used Parashari seven-graha table. It is a
    sign-based relationship classification, not a strength score or prediction.
    """
    positions = {}
    for name in PLANET_KEYS:
        if name not in planets:
            raise ValueError(f"{name} position is required for friendship calculations")
        positions[name] = _position_index(
            planets[name].get("sign_index"), f"{name} sign index", 0, 11
        )

    result = {}
    for source in PLANET_KEYS:
        result[source] = {}
        for target in PLANET_KEYS:
            if source == target:
                continue
            natural = (
                "friend" if target in NATURAL_FRIENDS[source]
                else "enemy" if target in NATURAL_ENEMIES[source]
                else "neutral"
            )
            offset = ((positions[target] - positions[source]) % 12) + 1
            temporary = "friend" if offset in TEMPORARY_FRIEND_OFFSETS else "enemy"

            if natural == "friend":
                five_fold = "intimate_friend" if temporary == "friend" else "neutral"
            elif natural == "enemy":
                five_fold = "neutral" if temporary == "friend" else "bitter_enemy"
            else:
                five_fold = "friend" if temporary == "friend" else "enemy"

            result[source][target] = {
                "natural": natural,
                "temporary": temporary,
                "five_fold": five_fold,
                "house_distance": offset,
            }
    return {
        "relationships": result,
        "method": (
            "Parashari seven-graha natural friendship table combined with "
            "temporary friendship from sign distances 2, 3, 4, 10, 11, 12. "
            "Rahu/Ketu excluded; no numeric strength score is implied."
        ),
    }
