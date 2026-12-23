"""House-lord synthesis and focused life-area summaries for D1.

These are transparent structural indicators, not deterministic predictions.
They combine house ownership, lord placement, sign dignity, combustion and
classical graha-drishti targets. Full Shadbala and Ashtakavarga are separate.
"""
from __future__ import annotations

SIGNS = ("Aries","Taurus","Gemini","Cancer","Leo","Virgo","Libra","Scorpio","Sagittarius","Capricorn","Aquarius","Pisces")
SIGN_LORDS = ("Mars","Venus","Mercury","Moon","Sun","Mercury","Venus","Mars","Jupiter","Saturn","Saturn","Jupiter")
HI = {
 "Sun":"सूर्य","Moon":"चंद्र","Mars":"मंगल","Mercury":"बुध","Jupiter":"गुरु",
 "Venus":"शुक्र","Saturn":"शनि","Rahu":"राहु","Ketu":"केतु"
}
HOUSE_NAMES = {
 1:"लग्न",2:"धन",3:"पराक्रम",4:"सुख",5:"विद्या",6:"ऋण-रोग-प्रतियोगिता",
 7:"विवाह-साझेदारी",8:"आयु-परिवर्तन",9:"भाग्य-धर्म",10:"कर्म-करियर",
 11:"लाभ-आय",12:"व्यय-विदेश"
}


def _lordships(asc_sign: int) -> dict[str, list[int]]:
    result = {planet: [] for planet in SIGN_LORDS}
    for house in range(1,13):
        result[SIGN_LORDS[(asc_sign + house - 1) % 12]].append(house)
    return result


def analyze_bhavesh(ascendant: dict, planets: dict, strength: dict, aspects: dict) -> dict:
    asc_sign = int(ascendant["sign_index"])
    lordships = _lordships(asc_sign)
    rows = []
    for house in range(1,13):
        sign_index = (asc_sign + house - 1) % 12
        lord = SIGN_LORDS[sign_index]
        pos = planets[lord]
        rows.append({
            "house": house, "house_name": HOUSE_NAMES[house],
            "sign": SIGNS[sign_index], "lord": lord, "lord_hi": HI[lord],
            "lord_house": int(pos["house"]), "lord_sign": pos["sign"],
            "lord_dignity": strength.get(lord,{}).get("dignity",""),
            "lord_combust": bool(strength.get(lord,{}).get("combust",False)),
            "lord_retrograde": bool(pos.get("retrograde",False)),
            "owns_houses": lordships[lord],
            "interpretation": f"भावेश {HI[lord]} भाव {pos['house']} में {pos['sign']} राशि में स्थित है।"
        })

    domains = {
      "wealth": {"title":"धन और आर्थिक स्थिति","houses":[2,5,9,11],"focus":[2,11,5,9],
                 "meaning":"धन-संचय, आय, कौशल/बुद्धि और भाग्य से जुड़े भावों का संयुक्त संकेत।"},
      "career": {"title":"करियर और कर्म","houses":[2,6,10,11],"focus":[10,6,11,2],
                 "meaning":"कर्म, सेवा/प्रतियोगिता, आय और संसाधनों के भावों का संयुक्त संकेत।"},
      "marriage": {"title":"विवाह और साझेदारी","houses":[2,7,8,11,12],"focus":[7,2,8,11,12],
                   "meaning":"साझेदारी, परिवार, वैवाहिक निकटता, लाभ और निजी जीवन से जुड़े भाव।"},
    }
    reports = {}
    for key, spec in domains.items():
        factors = []
        for h in spec["focus"]:
            row = rows[h-1]
            lord = row["lord"]
            p = planets[lord]
            strengths = strength.get(lord,{})
            received_by = [planet for planet, targets in aspects.items()
                           if any(t["target_house"] == h for t in targets)]
            factors.append({
                "house":h, "house_name":HOUSE_NAMES[h], "lord":lord,
                "lord_house":int(p["house"]), "lord_sign":p["sign"],
                "dignity":strengths.get("dignity",""),
                "combust":bool(strengths.get("combust",False)),
                "retrograde":bool(p.get("retrograde",False)),
                "aspected_by":received_by,
                "summary":f"भाव {h} का स्वामी {HI[lord]} भाव {p['house']} में है।"
            })
        reports[key] = {"title":spec["title"],"meaning":spec["meaning"],"factors":factors,
                        "caveat":"यह D1 का प्रारंभिक संरचनात्मक सार है; विवाह हेतु D9/दशा, करियर हेतु दशा-दशमांश और धन हेतु अष्टकवर्ग/दशा के बिना निष्कर्ष न निकालें।"}
    return {
      "bhavesh": rows,
      "life_areas": reports,
      "method":"Whole-sign D1; राशि स्वामित्व और उपलब्ध ग्रहबल/दृष्टि संकेत।",
      "disclaimer":"इन संकेतों से विवाह, नौकरी या धन की निश्चित घटना/तारीख तय नहीं होती।"
    }
