"""Pinda calculations after Trikona and Ekadhipatya Shodhana.

BPHS Ch. 69 gives Rashi and Graha multipliers, but the prose and the
parenthetical multiplier tables in the commonly circulated English text
disagree. Both readings are returned explicitly; the prose reading is the
default and is never silently mixed with the alternate table.
"""
from __future__ import annotations

PLANETS = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
SIGNS = ("Aries","Taurus","Gemini","Cancer","Leo","Virgo",
         "Libra","Scorpio","Sagittarius","Capricorn","Aquarius","Pisces")

# BPHS Ch. 69 prose reading.
RASHI_MULTIPLIERS_PROSE = (7,10,8,4,10,6,7,8,9,6,11,12)
GRAHA_MULTIPLIERS_PROSE = {
    "Sun":6,"Moon":6,"Mars":3,"Mercury":6,"Jupiter":10,"Venus":7,"Saturn":6
}

# Parenthetical Rāśimān/Grahamān charts printed in the same English edition.
# The Rāśimān chart differs only for Capricorn; Grahamān differs for all but
# Jupiter and Venus. This alternate is surfaced for auditability.
RASHI_MULTIPLIERS_TABLE = (7,10,8,4,10,6,7,8,9,5,11,12)
GRAHA_MULTIPLIERS_TABLE = {
    "Sun":5,"Moon":5,"Mars":8,"Mercury":5,"Jupiter":10,"Venus":7,"Saturn":5
}


def _calculate_variant(reduced_tables: dict, planet_signs: dict[str,int],
                       rashi_multipliers: tuple[int,...],
                       graha_multipliers: dict[str,int]) -> dict:
    result = {}
    occupied_by_sign = {s: [] for s in range(12)}
    for planet in PLANETS:
        if planet not in planet_signs:
            raise KeyError(f"Missing classical planet sign: {planet}")
        occupied_by_sign[int(planet_signs[planet]) % 12].append(planet)

    for planet in PLANETS:
        rows = reduced_tables[planet]["by_sign"]
        bindus = [int(row["bindus"]) for row in rows]
        rashi_rows = []
        rashi_pinda = 0
        graha_pinda = 0
        for sign_index, value in enumerate(bindus):
            rashi_component = value * rashi_multipliers[sign_index]
            occupants = sorted(occupied_by_sign[sign_index])
            graha_components = [
                {"graha": name, "multiplier": graha_multipliers[name],
                 "pinda": value * graha_multipliers[name]}
                for name in occupants
            ]
            graha_component = sum(item["pinda"] for item in graha_components)
            rashi_pinda += rashi_component
            graha_pinda += graha_component
            rashi_rows.append({
                "sign": SIGNS[sign_index], "sign_index": sign_index,
                "reduced_bindus": value,
                "rashi_multiplier": rashi_multipliers[sign_index],
                "rashi_pinda": rashi_component,
                "occupants": occupants,
                "graha_components": graha_components,
                "graha_pinda": graha_component,
            })
        result[planet] = {
            "rashi_pinda": rashi_pinda,
            "graha_pinda": graha_pinda,
            "shodhya_pinda": rashi_pinda + graha_pinda,
            "by_sign": rashi_rows,
        }
    return result


def calculate_pinda(ashtakavarga_shodhana: dict,
                    planet_signs: dict[str,int]) -> dict:
    """Calculate Rashi Pinda, Graha Pinda and Shodhya Pinda for all seven BAVs."""
    reduced = (ashtakavarga_shodhana.get("ekadhipatya_shodhana") or {}).get(
        "bhinna_ashtakavarga"
    )
    if not reduced:
        raise ValueError("Ekadhipatya-shodhana BAV tables are required for Pinda")
    for planet in PLANETS:
        if planet not in reduced:
            raise KeyError(f"Missing Ekadhipatya-shodhana table: {planet}")
    prose = _calculate_variant(reduced, planet_signs,
                               RASHI_MULTIPLIERS_PROSE,
                               GRAHA_MULTIPLIERS_PROSE)
    alternate = _calculate_variant(reduced, planet_signs,
                                   RASHI_MULTIPLIERS_TABLE,
                                   GRAHA_MULTIPLIERS_TABLE)
    return {
        "method": "BPHS Chapter 69: Pinda after Trikona and Ekadhipatya Shodhana",
        "default_variant": "prose_reading",
        "variants": {
            "prose_reading": {
                "rashi_multipliers": dict(zip(SIGNS,RASHI_MULTIPLIERS_PROSE)),
                "graha_multipliers": dict(GRAHA_MULTIPLIERS_PROSE),
                "by_planet": prose,
            },
            "parenthetical_table_reading": {
                "rashi_multipliers": dict(zip(SIGNS,RASHI_MULTIPLIERS_TABLE)),
                "graha_multipliers": dict(GRAHA_MULTIPLIERS_TABLE),
                "by_planet": alternate,
            },
        },
        "note": "ग्रंथ के एक ही अंग्रेज़ी संस्करण में गद्य-पाठ और कोष्ठक में दी गई गुणक-सारणियों में अंतर है। इसलिए दोनों गणनाएँ दिखाई गई हैं; default prose_reading है। Graha Pinda में सात पारंपरिक ग्रहों के गुणक लागू हैं; Rahu/Ketu के लिए इस अध्याय में गुणक निर्दिष्ट नहीं हैं। यह गणितीय पारंपरिक संकेत है, निश्चित फलादेश नहीं।",
    }
