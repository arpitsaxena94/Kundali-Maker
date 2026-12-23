"""Sidereal transit snapshot using the chart's Lahiri/whole-sign conventions."""
from __future__ import annotations
from datetime import datetime, timezone
import swisseph as swe

SIGNS = ("Aries","Taurus","Gemini","Cancer","Leo","Virgo","Libra","Scorpio","Sagittarius","Capricorn","Aquarius","Pisces")
BODIES = (("Sun",swe.SUN),("Moon",swe.MOON),("Mars",swe.MARS),("Mercury",swe.MERCURY),
          ("Jupiter",swe.JUPITER),("Venus",swe.VENUS),("Saturn",swe.SATURN),
          ("Rahu",swe.MEAN_NODE))
ASPECTS = {"Mars":(4,7,8),"Jupiter":(5,7,9),"Saturn":(3,7,10)}


def _house(sign_index: int, asc_sign: int) -> int:
    return ((sign_index - asc_sign) % 12) + 1


def calculate_transit_snapshot(natal_ascendant: dict, natal_planets: dict,
                               as_of: datetime | None = None) -> dict:
    """Calculate transits at an aware instant; Rahu is mean node and Ketu opposite."""
    moment = as_of or datetime.now(timezone.utc)
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError("as_of must be timezone-aware")
    moment = moment.astimezone(timezone.utc)
    hour = moment.hour + moment.minute/60 + (moment.second + moment.microsecond/1e6)/3600
    jd = swe.julday(moment.year,moment.month,moment.day,hour)
    swe.set_sid_mode(swe.SIDM_LAHIRI)
    flags = swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED
    asc_sign = int(natal_ascendant["sign_index"])
    transits = {}
    for name, body in BODIES:
        vals, _ = swe.calc_ut(jd, body, flags)
        lon = vals[0] % 360
        sign_index = int(lon // 30)
        transits[name] = {"longitude":round(lon,6),"sign":SIGNS[sign_index],
                          "sign_index":sign_index,"degree":round(lon%30,4),
                          "house_from_lagna":_house(sign_index,asc_sign),
                          "retrograde":vals[3] < 0}
    ketu_lon = (transits["Rahu"]["longitude"] + 180) % 360
    ketu_sign = int(ketu_lon // 30)
    transits["Ketu"] = {"longitude":round(ketu_lon,6),"sign":SIGNS[ketu_sign],
                        "sign_index":ketu_sign,"degree":round(ketu_lon%30,4),
                        "house_from_lagna":_house(ketu_sign,asc_sign),"retrograde":True}

    contacts = []
    for t_name, t_pos in transits.items():
        for n_name, n_pos in natal_planets.items():
            diff = abs((t_pos["longitude"] - float(n_pos["longitude"]) + 180) % 360 - 180)
            if diff <= 3.0:
                contacts.append({"transit_graha":t_name,"natal_graha":n_name,
                                 "type":"close_conjunction","orb_degrees":round(diff,3)})
        if t_name in ASPECTS:
            for count in ASPECTS[t_name]:
                target_sign = (t_pos["sign_index"] + count - 1) % 12
                for n_name,n_pos in natal_planets.items():
                    if int(n_pos["sign_index"]) == target_sign:
                        contacts.append({"transit_graha":t_name,"natal_graha":n_name,
                                         "type":f"{count}th_sign_aspect",
                                         "target_sign":SIGNS[target_sign]})
    return {"as_of_utc":moment.isoformat(),"zodiac":"sidereal","ayanamsha":"Lahiri",
            "house_system":"Whole Sign","transiting_planets":transits,
            "natal_contacts":contacts,
            "note":"गोचर snapshot है, पूर्ण गोचर फलादेश नहीं। चंद्रमा/तेज़ ग्रहों की स्थिति शीघ्र बदलती है; दीर्घकालीन निष्कर्ष में दशा, D1/D9 और अन्य बल साथ देखें।"}
