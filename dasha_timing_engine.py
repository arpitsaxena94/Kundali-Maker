"""Life-area context for Vimshottari Mahadasha/Antardasha periods.

This reports traditional house connections only; it does not label a period
as guaranteed good/bad or forecast a concrete event.
"""
from __future__ import annotations

from datetime import datetime, timezone

DOMAINS = {
    "wealth": {"title":"धन", "houses":(2,5,9,11)},
    "career": {"title":"करियर", "houses":(2,6,10,11)},
    "marriage": {"title":"विवाह", "houses":(2,7,8,11,12)},
}


def _aware_utc(value: datetime, field: str) -> datetime:
    """Require an explicit timezone; never interpret naive dates as local time."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field} must include a UTC offset")
    return value.astimezone(timezone.utc)


def build_dasha_life_area_timing(dasha: dict, bhavesh_analysis: dict,
                                 planets: dict, as_of: datetime | None = None) -> dict:
    """Map MD/AD lords to life-area houses they own or occupy."""
    if as_of is None:
        as_of_utc = datetime.now(timezone.utc)
    else:
        as_of_utc = _aware_utc(as_of, "as_of")
    maha_periods = dasha.get("mahadasha_periods", [])
    output = {}
    for key, domain in DOMAINS.items():
        target_houses = set(domain["houses"])
        relevant_periods = []
        for maha in maha_periods:
            maha_lord = maha["lord"]
            for antar in maha.get("antardasha_periods", []):
                antar_lord = antar["lord"]
                links = []
                for lord in (maha_lord, antar_lord):
                    pos = planets.get(lord, {})
                    owned = next((row["owns_houses"] for row in bhavesh_analysis.get("bhavesh", [])
                                  if row["lord"] == lord), [])
                    related_owned = sorted(target_houses.intersection(owned))
                    occupied_house = pos.get("house")
                    reasons = []
                    if related_owned:
                        reasons.append("owns:" + ",".join(map(str, related_owned)))
                    if occupied_house in target_houses:
                        reasons.append("occupies:" + str(occupied_house))
                    if reasons:
                        links.append({"planet": lord, "reasons": reasons})
                start = _aware_utc(datetime.fromisoformat(antar["start_date"]), "antardasha start_date")
                end = _aware_utc(datetime.fromisoformat(antar["end_date"]), "antardasha end_date")
                if end <= start:
                    raise ValueError("antardasha end_date must be after start_date")
                relevant_periods.append({
                    "mahadasha_lord": maha_lord,
                    "antardasha_lord": antar_lord,
                    "start_date": antar["start_date"],
                    "end_date": antar["end_date"],
                    "active": start <= as_of_utc < end,
                    "related_grahas": links,
                    "has_house_connection": bool(links),
                })
        output[key] = {
            "title": domain["title"],
            "houses_considered": list(domain["houses"]),
            "periods": relevant_periods,
            "current_periods": [p for p in relevant_periods if p["active"]],
            "note": "भाव-स्वामित्व/स्थिति से जुड़े पारंपरिक समय-संकेत; शुभ-अशुभ या घटना की गारंटी नहीं। D9, गोचर, ग्रहबल और दशा-अंतर्दशा का संयुक्त परीक्षण आवश्यक है।",
        }
    return {
        "as_of_utc": as_of_utc.isoformat(),
        "life_area_timing": output,
        "disclaimer": "यह केवल D1 भाव-संबंध और Vimshottari MD/AD की संरचनात्मक mapping है; इसे निश्चित भविष्यवाणी या व्यक्तिगत निर्णय का एकमात्र आधार न मानें।",
    }
