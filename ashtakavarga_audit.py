"""Ashtakavarga consistency audit and transparent caveat reporting."""
from __future__ import annotations

EXPECTED = {"Sun": 48, "Moon": 49, "Mars": 39, "Mercury": 54,
            "Jupiter": 56, "Venus": 52, "Saturn": 39}


def audit_ashtakavarga(raw: dict, shodhana: dict, pinda: dict) -> dict:
    checks = []
    totals = raw.get("bhinna_ashtakavarga", {})
    for planet, expected in EXPECTED.items():
        actual = int(totals[planet]["total_bindus"])
        checks.append({"check": f"{planet} BAV total", "expected": expected,
                       "actual": actual, "passed": actual == expected})
    sav_total = int(raw["sarvashtakavarga"]["total_bindus"])
    checks.append({"check": "SAV total", "expected": 337,
                   "actual": sav_total, "passed": sav_total == 337})
    for stage in ("trikona_shodhana", "ekadhipatya_shodhana"):
        tables = shodhana[stage]["bhinna_ashtakavarga"]
        for planet, table in tables.items():
            nonnegative = all(int(row["bindus"]) >= 0 for row in table["by_sign"])
            checks.append({"check": f"{stage} {planet} non-negative",
                           "expected": "all >= 0",
                           "actual": min(int(row["bindus"]) for row in table["by_sign"]),
                           "passed": nonnegative})
    pinda_ok = all(
        int(row["shodhya_pinda"]) ==
        int(row["rashi_pinda"]) + int(row["graha_pinda"])
        for row in pinda["variants"]["prose_reading"]["by_planet"].values()
    )
    checks.append({"check": "Pinda arithmetic", "expected": "Rashi + Graha",
                   "actual": "verified" if pinda_ok else "mismatch",
                   "passed": pinda_ok})
    return {
        "status": "pass" if all(item["passed"] for item in checks) else "review",
        "checks": checks,
        "caveats": [
            "BAV fixed totals verify table arithmetic, not the authenticity of every classical benefic-position entry.",
            "Ekadhipatya Shodhana occupancy convention (especially nodes and Lagna) still needs verse-by-verse source validation.",
            "Pinda exposes two multiplier readings because the cited edition has conflicting prose and parenthetical tables.",
            "These checks are internal consistency checks, not proof of universal agreement among Jyotisha traditions.",
        ],
    }
