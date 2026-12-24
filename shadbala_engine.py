"""Preliminary Shadbala component indicators with geometric Dig Bala.

This is NOT a complete classical Shadbala calculation. It reports Uchcha,
geometric Dig, Paksha and Naisargika Bala for seven classical grahas. The
remaining Sthana, Kala, Chesta and Drik subcomponents are not silently guessed.
"""
from __future__ import annotations

import math

EXALTATION = {
    "Sun": (0, 10.0), "Moon": (1, 3.0), "Mars": (9, 28.0),
    "Mercury": (5, 15.0), "Jupiter": (3, 5.0), "Venus": (11, 27.0),
    "Saturn": (6, 20.0),
}
NATURAL = {
    "Saturn": 8.57, "Mars": 17.14, "Mercury": 25.71,
    "Jupiter": 34.29, "Venus": 42.86, "Moon": 51.43, "Sun": 60.0,
}
DIG_IDEAL = {
    "Sun": "MC", "Mars": "MC", "Moon": "IC", "Venus": "IC",
    "Jupiter": "ASC", "Mercury": "ASC", "Saturn": "DSC",
}
PAKSHA_BENEFICS = {"Moon", "Jupiter", "Venus", "Mercury"}


def _finite_degrees(value: float, field: str) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be a finite angle") from exc
    if not math.isfinite(result):
        raise ValueError(f"{field} must be a finite angle")
    return result


def angular_distance(a: float, b: float) -> float:
    a = _finite_degrees(a, "first angle")
    b = _finite_degrees(b, "second angle")
    return abs((a - b + 180.0) % 360.0 - 180.0)


def calculate_shadbala_indicators(
    planets: dict, ascendant_longitude: float, mc_longitude: float
) -> dict:
    """Calculate four explicitly scoped component indicators, in virupas."""
    required = {"Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"}
    if not required.issubset(planets):
        raise ValueError("Seven classical grahas are required")
    asc = _finite_degrees(ascendant_longitude, "ascendant longitude") % 360.0
    mc = _finite_degrees(mc_longitude, "MC longitude") % 360.0
    for name in required:
        _finite_degrees(planets[name].get("longitude"), f"{name} longitude")
    angles = {"ASC": asc, "DSC": (asc + 180.0) % 360.0,
              "MC": mc, "IC": (mc + 180.0) % 360.0}

    elongation = (float(planets["Moon"]["longitude"]) -
                  float(planets["Sun"]["longitude"])) % 360.0
    phase_arc = elongation if elongation <= 180.0 else 360.0 - elongation
    waxing = elongation <= 180.0
    paksha_benefic = 60.0 * phase_arc / 180.0 if waxing else 60.0 * (1.0 - phase_arc / 180.0)
    paksha_malefic = 60.0 - paksha_benefic

    result = {}
    for name in NATURAL:
        pos = planets[name]
        exalt_sign, exalt_degree = EXALTATION[name]
        debil_longitude = (exalt_sign * 30.0 + exalt_degree + 180.0) % 360.0
        distance_from_debilitation = angular_distance(pos["longitude"], debil_longitude)
        uchcha = distance_from_debilitation / 3.0
        ideal = DIG_IDEAL[name]
        dig_distance = angular_distance(pos["longitude"], angles[ideal])
        dig = 60.0 * (1.0 - dig_distance / 180.0)
        paksha = paksha_benefic if name in PAKSHA_BENEFICS else paksha_malefic
        components = {
            "uchcha_bala": round(uchcha, 2),
            "dig_bala_geometric": round(dig, 2),
            "paksha_bala_phase_estimate": round(paksha, 2),
            "naisargika_bala": NATURAL[name],
        }
        result[name] = {
            "components": components,
            "partial_total": round(sum(components.values()), 2),
            "dig_bala_ideal_point": ideal,
            "dig_bala_angular_distance": round(dig_distance, 3),
            "motion": "वक्री" if pos.get("retrograde") else "मार्गी",
            "notes": "दिग्बल ASC/DSC/MC/IC से कोणीय दूरी पर; पक्षबल चंद्र-सूर्य phase arc का सरल अनुमान है। यह पूर्ण षड्बल नहीं।",
        }
    return {
        "method": "Preliminary four-component indicators; not complete classical Shadbala",
        "units": "virupas",
        "angles": {key: round(value, 6) for key, value in angles.items()},
        "elongation_moon_sun": round(elongation, 6),
        "waxing_moon": waxing,
        "by_planet": result,
        "omitted_components": [
            "Sthana Bala: Saptavargaja, Ojayugma and Kendradi components",
            "Full Kala Bala: Nathonnata, Tribhaga, Varsha, Masa, Dina, Hora, Ayana and other components",
            "Chesta Bala from validated planetary motion/Chesta Kendra rules",
            "Drik Bala from quantified benefic/malefic aspects",
        ],
        "disclaimer": "कुल स्कोर को पारंपरिक पूर्ण षड्बल न मानें; शेष घटक अभी शामिल नहीं हैं।",
    }
