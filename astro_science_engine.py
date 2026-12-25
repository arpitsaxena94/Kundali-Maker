"""Scientific ephemeris-derived metrics shown alongside (not as proof of) astrology.

Newtonian values use Swiss Ephemeris geocentric distances and standard body masses.
They are physical astronomy calculations, not astrological strength or causal claims.
"""
from __future__ import annotations

import math

G = 6.67430e-11
AU_METRES = 149_597_870_700.0
EARTH_MASS_KG = 5.9722e24
BODY_MASSES_KG = {
    "Sun": 1.98847e30,
    "Moon": 7.342e22,
    "Mercury": 3.3011e23,
    "Venus": 4.8675e24,
    "Mars": 6.4171e23,
    "Jupiter": 1.8982e27,
    "Saturn": 5.6834e26,
    "Rahu": None,
    "Ketu": None,
}


def _finite(value, label):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{label} must be finite")
    return number


def _progression_summary(values):
    terms = [_finite(value, "progression term") for value in values]
    if len(terms) < 3:
        return {"terms": terms, "note": "कम-से-कम तीन terms चाहिए।"}
    differences = [terms[i + 1] - terms[i] for i in range(len(terms) - 1)]
    ratios = [terms[i + 1] / terms[i] for i in range(len(terms) - 1) if abs(terms[i]) > 1e-12]
    reciprocals = [1.0 / value for value in terms if abs(value) > 1e-12]
    reciprocal_differences = [reciprocals[i + 1] - reciprocals[i] for i in range(len(reciprocals) - 1)]
    mean_diff = sum(differences) / len(differences)
    mean_ratio = sum(ratios) / len(ratios) if ratios else None
    return {
        "terms": [round(value, 8) for value in terms],
        "ap": {"differences": [round(value, 8) for value in differences],
               "mean_difference": round(mean_diff, 8),
               "spread": round(max(differences) - min(differences), 8)},
        "gp": {"ratios": [round(value, 8) for value in ratios],
               "mean_ratio": round(mean_ratio, 8) if mean_ratio is not None else None,
               "spread": round(max(ratios) - min(ratios), 8) if ratios else None},
        "hp": {"reciprocal_terms": [round(value, 8) for value in reciprocals],
               "reciprocal_differences": [round(value, 8) for value in reciprocal_differences],
               "spread": round(max(reciprocal_differences) - min(reciprocal_differences), 8) if reciprocal_differences else None},
        "note": "AP/GP/HP यहाँ numerical pattern diagnostics हैं; ग्रहों की चाल या फलादेश के नियम नहीं।",
    }


def calculate_astrological_science_metrics(planets: dict, dasha: dict) -> dict:
    """Attach real ephemeris speed/distance, progression diagnostics and Newton gravity."""
    physical = []
    gravity = []
    for name, position in planets.items():
        longitude = _finite(position["longitude"], f"{name} longitude") % 360.0
        speed = _finite(position.get("longitude_speed_deg_day", 0.0), f"{name} angular speed")
        physical.append({"name": name, "longitude": longitude, "speed_deg_day": speed,
                         "speed_rad_second": round(speed * math.pi / 180.0 / 86400.0, 14),
                         "trig_cos": round(math.cos(math.radians(longitude)), 10),
                         "trig_sin": round(math.sin(math.radians(longitude)), 10),
                         "logistic_speed_index": round(1.0 / (1.0 + math.exp(-max(-700.0, min(700.0, speed)))), 8),
                         "retrograde": speed < 0})
        mass = BODY_MASSES_KG.get(name)
        distance_au = position.get("distance_au")
        if mass and distance_au is not None:
            distance_m = _finite(distance_au, f"{name} distance") * AU_METRES
            if distance_m > 0:
                acceleration = G * mass / (distance_m * distance_m)
                force = G * EARTH_MASS_KG * mass / (distance_m * distance_m)
                gravity.append({
                    "body": name, "distance_au": round(distance_au, 9),
                    "mass_kg": mass, "acceleration_at_earth_m_s2": acceleration,
                    "earth_body_force_newton": force,
                    "log10_force_newton": math.log10(force) if force > 0 else None,
                })

    ordered = sorted(physical, key=lambda item: item["longitude"])
    gaps = []
    for index, item in enumerate(ordered):
        nxt = ordered[(index + 1) % len(ordered)]
        gap = (nxt["longitude"] - item["longitude"]) % 360.0
        gaps.append(gap)
    angular_separations = []
    for index, first in enumerate(physical):
        for second in physical[index + 1:]:
            delta = math.radians(second["longitude"] - first["longitude"])
            separation = math.degrees(math.atan2(abs(math.sin(delta)), math.cos(delta)))
            angular_separations.append({
                "first": first["name"], "second": second["name"],
                "separation_deg": round(separation, 6),
            })
    maha = dasha.get("mahadasha_periods", [])
    durations = [float(item["duration_years"]) for item in maha if float(item.get("duration_years", 0)) > 0]
    return {
        "planetary_motion": physical,
        "trigonometric_projection": [{"name": item["name"], "cos_longitude": item["trig_cos"], "sin_longitude": item["trig_sin"]} for item in physical],
        "angular_separations": angular_separations,
        "angular_gap_progressions": _progression_summary(gaps),
        "vimshottari_duration_progressions": _progression_summary(durations),
        "newtonian_gravity": {
            "earth_body_interactions": gravity,
            "gravitational_constant": G,
            "earth_mass_kg": EARTH_MASS_KG,
            "note": "Force/acceleration are Newtonian estimates from geocentric ephemeris distance. log10(force) is a scale aid, not an astrological score. Rahu/Ketu are mathematical nodes, not physical massive bodies. These tiny gravitational values do not validate astrological influence.",
        },
        "laws_mapping": {
            "first_law": "एक epoch की ephemeris से velocity मिलती है; acceleration/force का निष्कर्ष बिना multi-epoch vector data के नहीं निकाला गया।",
            "second_law": "F = ma; नीचे Earth-body gravitational force और पृथ्वी पर उस body का acceleration दिया गया है।",
            "third_law": "हर दो-body gravitational interaction में बल बराबर और विपरीत होता है।",
        },
        "scope_note": "Swiss Ephemeris apparent geocentric positions; angular speed degrees/day. यह वैज्ञानिक खगोल-गणना है, ज्योतिषीय प्रभाव का प्रमाण नहीं।",
    }
