"""Classical Parashari Ashtakavarga: seven BAV tables and SAV.

Each of the seven classical planets receives bindus from seven grahas plus
Lagna. Rahu/Ketu are not contributors in this standard scheme. Tables use
whole-sign counting and the commonly used BPHS benefic-position lists.
"""
from __future__ import annotations

SIGNS = ("Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
         "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces")
PLANETS = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
CONTRIBUTORS = PLANETS + ("Lagna",)

BENEFIC_HOUSES = {
    "Sun": {
        "Sun": (1,2,4,7,8,9,10,11), "Moon": (3,6,10,11),
        "Mars": (1,2,4,7,8,9,10,11), "Mercury": (3,5,6,9,10,11,12),
        "Jupiter": (5,6,9,11), "Venus": (6,7,12),
        "Saturn": (1,2,4,7,8,9,10,11), "Lagna": (3,4,6,10,11,12),
    },
    "Moon": {
        "Sun": (3,6,7,8,10,11), "Moon": (1,3,6,7,10,11),
        "Mars": (2,3,5,6,9,10,11), "Mercury": (1,3,4,5,7,8,10,11),
        "Jupiter": (1,4,7,8,10,11,12), "Venus": (3,4,5,7,9,10,11),
        "Saturn": (3,5,6,11), "Lagna": (3,6,10,11),
    },
    "Mars": {
        "Sun": (3,5,6,10,11), "Moon": (3,6,11),
        "Mars": (1,2,4,7,8,10,11), "Mercury": (3,5,6,11),
        "Jupiter": (6,10,11,12), "Venus": (6,8,11,12),
        "Saturn": (1,4,7,8,9,10,11), "Lagna": (1,3,6,10,11),
    },
    "Mercury": {
        "Sun": (5,6,9,11,12), "Moon": (2,4,6,8,10,11),
        "Mars": (1,2,4,7,8,9,10,11), "Mercury": (1,3,5,6,9,10,11,12),
        "Jupiter": (6,8,11,12), "Venus": (1,2,3,4,5,8,9,11),
        "Saturn": (1,2,4,7,8,9,10,11), "Lagna": (1,2,4,6,8,10,11),
    },
    "Jupiter": {
        "Sun": (1,2,3,4,7,8,9,10,11), "Moon": (2,5,7,9,11),
        "Mars": (1,2,4,7,8,10,11), "Mercury": (1,2,4,5,6,9,10,11),
        "Jupiter": (1,2,3,4,7,8,10,11), "Venus": (2,5,6,9,10,11),
        "Saturn": (3,5,6,12), "Lagna": (1,2,4,5,6,7,9,10,11),
    },
    "Venus": {
        "Sun": (8,11,12), "Moon": (1,2,3,4,5,8,9,11,12),
        "Mars": (3,5,6,9,11,12), "Mercury": (3,5,6,9,11),
        "Jupiter": (5,8,9,10,11), "Venus": (1,2,3,4,5,8,9,10,11),
        "Saturn": (3,4,5,8,9,10,11), "Lagna": (1,2,3,4,5,8,9,11),
    },
    "Saturn": {
        "Sun": (1,2,4,7,8,10,11), "Moon": (3,6,11),
        "Mars": (3,5,6,10,11,12), "Mercury": (6,8,9,10,11,12),
        "Jupiter": (5,6,11,12), "Venus": (6,11,12),
        "Saturn": (3,5,6,11), "Lagna": (1,3,4,6,10,11),
    },
}
EXPECTED_TOTALS = {"Sun":48,"Moon":49,"Mars":39,"Mercury":54,
                   "Jupiter":56,"Venus":52,"Saturn":39}


def calculate_ashtakavarga(planet_signs: dict[str, int], ascendant_sign: int) -> dict:
    """Return each BAV by zodiac sign and ascendant-relative house, plus SAV."""
    positions = {name: int(planet_signs[name]) % 12 for name in PLANETS}
    positions["Lagna"] = int(ascendant_sign) % 12
    bhinna = {}
    house_tables = {}
    for planet in PLANETS:
        sign_points = [0] * 12
        for contributor in CONTRIBUTORS:
            contributor_sign = positions[contributor]
            for counted_house in BENEFIC_HOUSES[planet][contributor]:
                target_sign = (contributor_sign + counted_house - 1) % 12
                sign_points[target_sign] += 1
        if sum(sign_points) != EXPECTED_TOTALS[planet]:
            raise ArithmeticError(f"Invalid {planet} BAV total: {sum(sign_points)}")
        bhinna[planet] = {
            "by_sign": [{"sign": SIGNS[s], "sign_index": s, "bindus": sign_points[s]}
                        for s in range(12)],
            "by_house": [
                {"house": h+1, "sign": SIGNS[(int(ascendant_sign)+h)%12],
                 "sign_index": (int(ascendant_sign)+h)%12,
                 "bindus": sign_points[(int(ascendant_sign)+h)%12]}
                for h in range(12)
            ],
            "total_bindus": sum(sign_points),
        }
        house_tables[planet] = [sign_points[(int(ascendant_sign)+h)%12] for h in range(12)]

    sav_points = [sum(bhinna[p]["by_sign"][s]["bindus"] for p in PLANETS)
                  for s in range(12)]
    sav = {
        "by_sign": [{"sign": SIGNS[s], "sign_index": s, "bindus": sav_points[s]}
                    for s in range(12)],
        "by_house": [
            {"house": h+1, "sign": SIGNS[(int(ascendant_sign)+h)%12],
             "sign_index": (int(ascendant_sign)+h)%12,
             "bindus": sav_points[(int(ascendant_sign)+h)%12]}
            for h in range(12)
        ],
        "total_bindus": sum(sav_points),
    }
    if sav["total_bindus"] != 337:
        raise ArithmeticError(f"Invalid Sarvashtakavarga total: {sav['total_bindus']}")
    return {
        "method": "Parashari/BPHS standard benefic-position tables; whole-sign counting",
        "contributors": list(CONTRIBUTORS),
        "bhinna_ashtakavarga": bhinna,
        "sarvashtakavarga": sav,
        "interpretation_note": "Bindu counts are traditional comparative indicators, not guaranteed outcomes. This is the unmodified Rashi Ashtakavarga; Trikona/Ekadhipatya Shodhana and Pinda calculations are not applied.",
    }


TRIKONA_GROUPS = ((0,4,8),(1,5,9),(2,6,10),(3,7,11))
OWNED_SIGN_PAIRS = ((0,7),(1,6),(2,5),(8,11),(9,10))


def _trikona_shodhana(values: list[int]) -> list[int]:
    """Apply BPHS trinal reduction; a zero in a trine leaves it unchanged."""
    result = list(values)
    for group in TRIKONA_GROUPS:
        tri = [values[i] for i in group]
        if 0 in tri:
            continue
        minimum = min(tri)
        for sign_index in group:
            result[sign_index] -= minimum
    return result


def _ekadhipatya_shodhana(values: list[int], occupied: set[int]) -> list[int]:
    """Apply BPHS paired-sign reduction after Trikona Shodhana."""
    result = list(values)
    for first, second in OWNED_SIGN_PAIRS:
        a, b = values[first], values[second]
        # BPHS: when only one sign has a bindu and the other has none,
        # no Ekadhipatya reduction is performed.
        if (a == 0) != (b == 0):
            continue
        first_occupied = first in occupied
        second_occupied = second in occupied
        if first_occupied and second_occupied:
            continue
        if not first_occupied and not second_occupied:
            if a == b:
                result[first] = 0
                result[second] = 0
            else:
                smaller = min(a, b)
                result[first] = smaller
                result[second] = smaller
        elif first_occupied:
            result[second] = max(0, b - a)
        else:
            result[first] = max(0, a - b)
    return result


def calculate_shodhana(ashtakavarga: dict, planet_signs: dict[str, int]) -> dict:
    """Return Trikona and Ekadhipatya reduced BAVs and aggregate SAV tables."""
    occupied = {int(sign) % 12 for sign in planet_signs.values()}
    trikona = {}
    ekadhipatya = {}
    for planet in PLANETS:
        raw = [row["bindus"] for row in ashtakavarga["bhinna_ashtakavarga"][planet]["by_sign"]]
        tri = _trikona_shodhana(raw)
        eka = _ekadhipatya_shodhana(tri, occupied)
        trikona[planet] = tri
        ekadhipatya[planet] = eka

    def aggregate(tables: dict[str, list[int]]) -> list[int]:
        return [sum(tables[p][s] for p in PLANETS) for s in range(12)]

    tri_sav = aggregate(trikona)
    eka_sav = aggregate(ekadhipatya)

    def shape(values: list[int], ascendant_sign: int) -> dict:
        return {
            "by_sign": [{"sign": SIGNS[s], "sign_index": s, "bindus": values[s]} for s in range(12)],
            "by_house": [{"house": h+1, "sign": SIGNS[(ascendant_sign+h)%12],
                          "bindus": values[(ascendant_sign+h)%12]} for h in range(12)],
            "total_bindus": sum(values),
        }

    asc_sign = int(ashtakavarga["sarvashtakavarga"]["by_house"][0]["sign_index"])
    def planet_tables(tables: dict[str, list[int]]) -> dict:
        return {p: shape(tables[p], asc_sign) for p in PLANETS}

    return {
        "method": "BPHS Ch. 67–68: Trikona Shodhana followed by Ekadhipatya Shodhana",
        "occupied_signs": sorted(occupied),
        "trikona_shodhana": {
            "bhinna_ashtakavarga": planet_tables(trikona),
            "sarvashtakavarga": shape(tri_sav, asc_sign),
        },
        "ekadhipatya_shodhana": {
            "bhinna_ashtakavarga": planet_tables(ekadhipatya),
            "sarvashtakavarga": shape(eka_sav, asc_sign),
        },
        "note": "Shodhana changes bindu totals; the original unmodified BAV/SAV remains separately available. Pinda calculations are not included.",
    }
