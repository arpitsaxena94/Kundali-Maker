"""Rule-based detection of selected classical Vedic yogas.

These are structural checks only. Full interpretation requires dignity,
combustion, aspects, strength, divisional charts and context.
"""
from __future__ import annotations

OWN_SIGNS = {
    "Mars": {0, 7}, "Mercury": {2, 5}, "Jupiter": {8, 11},
    "Venus": {1, 6}, "Saturn": {9, 10},
}
EXALTATION_SIGNS = {
    "Mars": 9, "Mercury": 5, "Jupiter": 3, "Venus": 11, "Saturn": 6,
}
KENDRA_HOUSES = {1, 4, 7, 10}


def _same_sign(planets: dict, first: str, second: str) -> bool:
    return planets[first]["sign_index"] == planets[second]["sign_index"]


def detect_yogas(ascendant: dict, planets: dict) -> list[dict]:
    """Detect a conservative subset of commonly referenced D1 yogas."""
    found = []

    def add(name: str, basis: str, rule: str) -> None:
        found.append({"name": name, "basis": basis, "rule": rule})

    if _same_sign(planets, "Sun", "Mercury"):
        add("Budha-Aditya Yoga", "Sun and Mercury occupy the same sign.",
            "Conjunction rule only; combustion and planetary strength are not assessed.")

    moon_house = planets["Moon"]["house"]
    jupiter_from_moon = ((planets["Jupiter"]["house"] - moon_house) % 12) + 1
    if jupiter_from_moon in KENDRA_HOUSES:
        add("Gaja-Kesari Yoga", "Jupiter is in a kendra (1st, 4th, 7th or 10th) from Moon.",
            "Basic kendra rule; aspects, dignity and afflictions are not assessed.")

    if _same_sign(planets, "Moon", "Mars"):
        add("Chandra-Mangala Yoga", "Moon and Mars occupy the same sign.",
            "Conjunction rule only; strength and afflictions are not assessed.")

    asc_index = ascendant["sign_index"]
    for planet, own_signs in OWN_SIGNS.items():
        position = planets[planet]
        dignified = position["sign_index"] in own_signs or (
            position["sign_index"] == EXALTATION_SIGNS[planet]
        )
        if dignified and position["house"] in KENDRA_HOUSES:
            names = {
                "Mars": "Ruchaka Mahapurusha Yoga",
                "Mercury": "Bhadra Mahapurusha Yoga",
                "Jupiter": "Hamsa Mahapurusha Yoga",
                "Venus": "Malavya Mahapurusha Yoga",
                "Saturn": "Sasha Mahapurusha Yoga",
            }
            add(names[planet],
                f'{planet} is in own or exaltation sign in kendra house {position["house"]}.',
                "Basic Pancha Mahapurusha condition; combustion, retrogression and strength need review.")

    # Dharma-Karmadhipati: conjunction of 9th- and 10th-house lords.
    ninth_sign = (asc_index + 8) % 12
    tenth_sign = (asc_index + 9) % 12
    sign_lords = ("Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury",
                  "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter")
    ninth_lord, tenth_lord = sign_lords[ninth_sign], sign_lords[tenth_sign]
    if ninth_lord != tenth_lord and _same_sign(planets, ninth_lord, tenth_lord):
        add("Dharma-Karmadhipati Yoga",
            f"{ninth_lord} (9th lord) and {tenth_lord} (10th lord) are conjunct.",
            "Conjunction rule only; mutual aspects and dignity are not included.")

    return found
