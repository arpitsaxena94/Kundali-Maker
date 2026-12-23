"""Transparent preliminary planetary-strength indicators.

This module deliberately does NOT label its sum as classical complete Shadbala:
it currently calculates Uchcha Bala, a whole-sign Dig Bala approximation,
Paksha Bala and Naisargika Bala. Sthana Bala's remaining subcomponents,
full Kala Bala, Chesta Bala and Drik Bala need further validated inputs/rules.
All values are in virupas-like points for comparison, not a certified classical
Shadbala total.
"""
from __future__ import annotations

EXALTATION = {
    "Sun": (0, 10.0), "Moon": (1, 3.0), "Mars": (9, 28.0),
    "Mercury": (5, 15.0), "Jupiter": (3, 5.0), "Venus": (11, 27.0),
    "Saturn": (6, 20.0),
}
NATURAL = {
    "Saturn": 8.57, "Mars": 17.14, "Mercury": 25.71,
    "Jupiter": 34.29, "Venus": 42.86, "Moon": 51.43, "Sun": 60.0,
}
DIG_IDEAL_HOUSE = {
    "Sun": 10, "Mars": 10, "Moon": 4, "Venus": 4,
    "Jupiter": 1, "Mercury": 1, "Saturn": 7,
}
BENEFICS_FOR_PAKSHA = {"Moon", "Jupiter", "Venus", "Mercury"}


def _angular_distance(a: float, b: float) -> float:
    return abs((float(a) - float(b) + 180.0) % 360.0 - 180.0)


def calculate_shadbala_indicators(planets: dict) -> dict:
    """Calculate four explicit strength indicators for the seven classical grahas."""
    if not all(name in planets for name in NATURAL):
        raise ValueError("Seven classical grahas are required")
    sun = float(planets["Sun"]["longitude"])
    moon = float(planets["Moon"]["longitude"])
    elongation = (moon - sun) % 360.0
    waxing_fraction = elongation / 360.0
    paksha_benefic = waxing_fraction * 60.0
    paksha_malefic = (1.0 - waxing_fraction) * 60.0
    result = {}
    for name in NATURAL:
        pos = planets[name]
        exalt_sign, exalt_degree = EXALTATION[name]
        debil_longitude = (exalt_sign * 30.0 + exalt_degree + 180.0) % 360.0
        distance_from_debilitation = _angular_distance(pos["longitude"], debil_longitude)
        uchcha = distance_from_debilitation / 3.0
        ideal = DIG_IDEAL_HOUSE[name]
        house_distance = abs(int(pos["house"]) - ideal)
        house_distance = min(house_distance, 12 - house_distance)
        dig = max(0.0, 60.0 - house_distance * 10.0)
        paksha = paksha_benefic if name in BENEFICS_FOR_PAKSHA else paksha_malefic
        naisargika = NATURAL[name]
        components = {
            "uchcha_bala": round(uchcha, 2),
            "dig_bala_whole_sign_estimate": round(dig, 2),
            "paksha_bala_estimate": round(paksha, 2),
            "naisargika_bala": round(naisargika, 2),
        }
        result[name] = {
            "components": components,
            "partial_total": round(sum(components.values()), 2),
            "motion": "वक्री" if pos.get("retrograde") else "मार्गी",
            "dig_bala_ideal_house": ideal,
            "notes": "यह चार घटकों का पारदर्शी प्रारंभिक स्कोर है; पूर्ण षड्बल नहीं। Dig Bala whole-sign house से अनुमानित और Paksha Bala सरल चंद्र-कलांश आधारित है।",
        }
    return {
        "method": "Preliminary four-component indicators; not complete classical Shadbala",
        "units": "virupa-like comparative points",
        "waxing_moon_fraction": round(waxing_fraction, 6),
        "by_planet": result,
        "omitted_components": [
            "Sthana Bala: Saptavargaja, Ojayugma and Kendradi components",
            "Full Kala Bala: Nathonnata, Tribhaga, Varsha, Masa, Dina, Hora, Ayana and other components",
            "Chesta Bala from validated planetary motion model",
            "Drik Bala from quantified benefic/malefic aspects",
        ],
        "disclaimer": "कुल स्कोर को पारंपरिक पूर्ण षड्बल न मानें; अभी कुछ घटक अनुपस्थित/अनुमानित हैं।",
    }
