
"""Parashari Shashtiamsha (D60) chart and traditional amsha labels."""
from __future__ import annotations

SIGNS = ("Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
         "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces")
LORDS = ("Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury",
         "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter")

# BPHS Ch. 6, Shashtiamsha names in odd-sign order.
NAMES = (
    "Ghora", "Rakshasa", "Deva", "Kubera", "Yaksha", "Kinnara",
    "Bhrashta", "Kulaghna", "Garala", "Vahni", "Maya", "Purishaka",
    "Apampathi", "Marutwan", "Kala", "Sarpa", "Amrita", "Indu",
    "Mridu", "Komala", "Heramba", "Brahma", "Vishnu", "Maheshwara",
    "Deva", "Ardra", "Kalinasa", "Kshiteesa", "Kamalakara", "Gulika",
    "Mrithyu", "Kaala", "Davagni", "Ghora", "Yama", "Kantaka",
    "Sudha", "Amrita", "Poornachandra", "Vishadagdha", "Kulanaasa",
    "Vamsakshaya", "Utpata", "Kaala", "Saumya", "Komala", "Seetala",
    "Karaladamshtra", "Chandramukhi", "Praveena", "Kalapavaka",
    "Dandayudha", "Nirmala", "Saumya", "Kroora", "Atiseetala",
    "Amrita", "Payodhi", "Bhramana", "Chandrarekha",
)
# Nature labels from the BPHS table. Kalinasa (#27) is marked contested.
NATURE = (
    "malefic", "malefic", "benefic", "benefic", "benefic", "benefic",
    "malefic", "malefic", "malefic", "malefic", "malefic", "malefic",
    "benefic", "benefic", "malefic", "malefic", "benefic", "benefic",
    "benefic", "benefic", "benefic", "benefic", "benefic", "benefic",
    "benefic", "benefic", "contested", "benefic", "benefic", "malefic",
    "malefic", "malefic", "malefic", "malefic", "malefic", "malefic",
    "benefic", "benefic", "benefic", "malefic", "malefic", "malefic",
    "malefic", "malefic", "benefic", "benefic", "benefic", "malefic",
    "benefic", "benefic", "malefic", "malefic", "benefic", "benefic",
    "malefic", "benefic", "benefic", "benefic", "malefic", "benefic",
)


def shashtiamsha_position(longitude: float) -> dict:
    """Return D60 sign plus BPHS Shashtiamsha name/nature for a sidereal longitude.

    Each sign has 60 half-degree parts. D60 sign counting starts from the
    natal sign, advancing one sign per part and wrapping every 12 parts.
    The amsha names run forward in odd signs and reverse in even signs.
    """
    value = float(longitude) % 360.0
    rashi = int(value // 30.0)
    degree = value % 30.0
    segment = min(int(degree / 0.5), 59)  # zero-based, [0, 59]
    sign_index = (rashi + segment) % 12
    name_index = segment if rashi % 2 == 0 else 59 - segment
    name = NAMES[name_index]
    nature = NATURE[name_index]
    return {
        "sign": SIGNS[sign_index],
        "sign_index": sign_index,
        "sign_lord": LORDS[sign_index],
        "division_part": segment + 1,
        "degree": round((degree - segment * 0.5) * 60.0, 6),
        "shashtiamsha_name": name,
        "shashtiamsha_number": name_index + 1,
        "nature": nature,
        "segment_start_degree": round(segment * 0.5, 6),
        "segment_end_degree": round((segment + 1) * 0.5, 6),
    }


def build_d60_chart(ascendant: dict, planets: dict) -> dict:
    asc = shashtiamsha_position(ascendant["longitude"])
    grahas = {}
    for name, position in planets.items():
        item = shashtiamsha_position(position["longitude"])
        item["house"] = ((item["sign_index"] - asc["sign_index"]) % 12) + 1
        item["retrograde"] = bool(position.get("retrograde", False))
        grahas[name] = item
    return {
        "division": "D60",
        "ascendant": asc,
        "planets": grahas,
        "method": (
            "BPHS Ch. 6: each sign is divided into 60 parts of 0°30′. "
            "D60 sign advances from the natal sign one sign per part; "
            "Shashtiamsha names run forward in odd signs and reverse in even signs."
        ),
        "birth_time_sensitivity": (
            "D60 is highly birth-time-sensitive: a small time/longitude change "
            "can move the ascendant or a planet across a 0°30′ boundary. "
            "Use only with a reliably recorded birth time."
        ),
    }


def analyze_d60(chart: dict) -> dict:
    rows = []
    for house in range(1, 13):
        sign_index = (chart["ascendant"]["sign_index"] + house - 1) % 12
        lord = LORDS[sign_index]
        lord_pos = chart["planets"][lord]
        occupants = sorted(
            name for name, pos in chart["planets"].items()
            if pos["sign_index"] == sign_index
        )
        rows.append({
            "house": house, "label": "समग्र जीवन संकेत", "sign": SIGNS[sign_index], "lord": lord,
            "lord_sign": lord_pos["sign"], "lord_house": lord_pos["house"], "occupants": occupants,
        })
    nature_counts = {
        "benefic": sum(p["nature"] == "benefic" for p in chart["planets"].values()),
        "malefic": sum(p["nature"] == "malefic" for p in chart["planets"].values()),
        "contested": sum(p["nature"] == "contested" for p in chart["planets"].values()),
    }
    return {
        "focus_houses": rows,
        "nature_counts": nature_counts,
        "note": (
            "D60 को BPHS में समग्र जीवन-संकेतों के लिए देखा गया है। "
            "शुभ/अशुभ नाम पारंपरिक वर्गीकरण हैं, निश्चित घटना या चरित्र-निर्णय नहीं। "
            "जन्म-समय की पुष्टि के बिना D60 फलित पर भरोसा न करें।"
        ),
    }
