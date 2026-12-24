"""Combine Vimshottari period lords with current transit house context."""
from __future__ import annotations

DOMAINS = {"wealth":(2,5,9,11),"career":(2,6,10,11),"marriage":(2,7,8,11,12)}


def synthesize_dasha_transits(dasha: dict, transit: dict, bhavesh: dict) -> dict:
    """Provide transparent active MD/AD links, not event predictions."""
    active_md = dasha.get("active_mahadasha")
    active_ad = dasha.get("active_antardasha")
    current = []
    for period in dasha.get("mahadasha_periods", []):
        if period.get("lord") == active_md:
            for ad in period.get("antardasha_periods", []):
                if ad.get("lord") == active_ad:
                    current = [active_md, active_ad]
                    break
            if current:
                break
    planets = transit.get("transiting_planets", {})
    results = {}
    for key, houses in DOMAINS.items():
        links = []
        for name in current:
            row = next((r for r in bhavesh.get("bhavesh", []) if r.get("lord") == name), None)
            owned = sorted(set(row.get("owns_houses", [])).intersection(houses)) if row else []
            natal_house = row.get("lord_house") if row else None
            links.append({"dasha_lord": name, "owns_relevant_houses": owned,
                          "natal_house": natal_house})
        transit_hits = []
        for name, pos in planets.items():
            house = pos.get("house_from_lagna")
            if house in houses:
                transit_hits.append({"graha": name, "house": house,
                                     "sign": pos.get("sign"),
                                     "retrograde": bool(pos.get("retrograde", False))})
        results[key] = {"dasha_lords": links,
                        "transit_occupants_in_relevant_houses": transit_hits,
                        "relevant_houses": list(houses)}
    return {"as_of_utc": transit.get("as_of_utc"), "active_mahadasha": active_md,
            "active_antardasha": active_ad, "life_areas": results,
            "note": "यह दशा-स्वामी के भाव-स्वामित्व और वर्तमान गोचर-भावों का पारदर्शी overlap है। इसे शुभ/अशुभ निर्णय या घटना की भविष्यवाणी न समझें; गोचर दृष्टि, अष्टकवर्ग और सूक्ष्म दशा अभी पूर्ण रूप से शामिल नहीं हैं।"}
