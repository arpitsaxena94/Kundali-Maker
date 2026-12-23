"""Expanded D1/D9 relationship structure; descriptive, never deterministic."""
from __future__ import annotations

SIGNS = ("Aries","Taurus","Gemini","Cancer","Leo","Virgo","Libra","Scorpio","Sagittarius","Capricorn","Aquarius","Pisces")
LORDS = ("Mars","Venus","Mercury","Moon","Sun","Mercury","Venus","Mars","Jupiter","Saturn","Saturn","Jupiter")
HINDI = {"Sun":"सूर्य","Moon":"चंद्र","Mars":"मंगल","Mercury":"बुध","Jupiter":"गुरु","Venus":"शुक्र","Saturn":"शनि","Rahu":"राहु","Ketu":"केतु"}
ASPECTS = {"Mars":(4,7,8),"Jupiter":(5,7,9),"Saturn":(3,7,10)}
CLASSICAL = ("Sun","Moon","Mars","Mercury","Jupiter","Venus","Saturn")
OWN = {"Sun":{4},"Moon":{3},"Mars":{0,7},"Mercury":{2,5},"Jupiter":{8,11},"Venus":{1,6},"Saturn":{9,10}}
EXALT = {"Sun":0,"Moon":1,"Mars":9,"Mercury":5,"Jupiter":3,"Venus":11,"Saturn":6}
DEBIL = {"Sun":6,"Moon":7,"Mars":3,"Mercury":11,"Jupiter":9,"Venus":5,"Saturn":0}
RELATION_HOUSES = (2,7,8,12)


def _dignity(planet: str, sign: int) -> str:
    if planet not in OWN:
        return "निर्णय शामिल नहीं"
    if sign == EXALT[planet]:
        return "उच्च राशि"
    if sign == DEBIL[planet]:
        return "नीच राशि"
    if sign in OWN[planet]:
        return "स्वराशि"
    return "अन्य राशि"


def _house_structure(asc: int, planets: dict, chart_name: str) -> list[dict]:
    rows = []
    for house in RELATION_HOUSES:
        sign = (asc + house - 1) % 12
        lord = LORDS[sign]
        lord_pos = planets[lord]
        occupants = sorted(n for n,p in planets.items() if int(p["sign_index"]) == sign)
        rows.append({
            "house": house, "label": {2:"परिवार/कुटुंब",7:"विवाह/साझेदारी",8:"निकटता/परिवर्तन",12:"निजता/शयन"}[house],
            "sign": SIGNS[sign], "lord": lord, "lord_sign": lord_pos["sign"],
            "lord_house": int(lord_pos["house"]), "lord_dignity": _dignity(lord, int(lord_pos["sign_index"])),
            "occupants": occupants, "chart": chart_name,
        })
    return rows


def analyze_d9_marriage(d1_ascendant: dict, d1_planets: dict, d9: dict,
                        d1_strength: dict | None = None) -> dict:
    d1_asc = int(d1_ascendant["sign_index"])
    d9_asc = int(d9["ascendant"]["sign_index"])
    d1_seventh, d9_seventh = (d1_asc + 6) % 12, (d9_asc + 6) % 12
    d1_lord, d9_lord = LORDS[d1_seventh], LORDS[d9_seventh]

    def aspects_to(sign_index: int, chart: dict) -> list[str]:
        found = []
        for name in CLASSICAL:
            pos = chart.get(name)
            if not pos:
                continue
            source = int(pos["sign_index"])
            if any((source + offset - 1) % 12 == sign_index for offset in ASPECTS.get(name, (7,))):
                found.append(name)
        return found

    def seventh(chart_name: str, sign: int, lord: str, planets: dict) -> dict:
        pos = planets[lord]
        return {"sign":SIGNS[sign],"sign_index":sign,"lord":lord,"lord_house":int(pos["house"]),
                "lord_sign":pos["sign"],"lord_dignity":_dignity(lord,int(pos["sign_index"])),
                "occupants":sorted(n for n,p in planets.items() if int(p["sign_index"]) == sign),
                "aspected_by":aspects_to(sign,planets),"chart":chart_name}

    d1_seventh_data = seventh("D1",d1_seventh,d1_lord,d1_planets)
    d9_seventh_data = seventh("D9",d9_seventh,d9_lord,d9["planets"])
    significators = {}
    for name in ("Venus","Jupiter"):
        p1,p9 = d1_planets[name],d9["planets"][name]
        significators[name] = {
            "d1":{"sign":p1["sign"],"house":int(p1["house"]),"dignity":(d1_strength or {}).get(name,{}).get("dignity",_dignity(name,int(p1["sign_index"]))),"combust":(d1_strength or {}).get(name,{}).get("combust")},
            "d9":{"sign":p9["sign"],"house":int(p9["house"]),"dignity":_dignity(name,int(p9["sign_index"]))},
            "vargottama":int(p1["sign_index"]) == int(p9["sign_index"]),
        }

    cross_chart = []
    for name in sorted({d1_lord,d9_lord,"Venus","Jupiter"}):
        p1,p9 = d1_planets[name],d9["planets"][name]
        cross_chart.append({"planet":name,"d1_sign":p1["sign"],"d1_house":int(p1["house"]),
            "d1_dignity":(d1_strength or {}).get(name,{}).get("dignity",_dignity(name,int(p1["sign_index"]))),
            "d9_sign":p9["sign"],"d9_house":int(p9["house"]),"d9_dignity":_dignity(name,int(p9["sign_index"])),
            "vargottama":int(p1["sign_index"]) == int(p9["sign_index"]),
            "retrograde_d1":bool(p1.get("retrograde",False))})

    return {
      "method":"D1/D9 whole-sign analysis; 2nd, 7th, 8th and 12th houses; seventh lords; Venus/Jupiter; dignity and vargottama flags.",
      "d1_seventh_house":d1_seventh_data,"d9_seventh_house":d9_seventh_data,
      "d1_relationship_houses":_house_structure(d1_asc,d1_planets,"D1"),
      "d9_relationship_houses":_house_structure(d9_asc,d9["planets"],"D9"),
      "significators":significators,"cross_chart_planets":cross_chart,
      "d1_seventh_lord":d1_seventh_data,"d9_seventh_lord":d9_seventh_data,
      "interpretation_note":"यह पारंपरिक ज्योतिषीय संरचना है, विवाह की निश्चितता, तारीख, जीवनसाथी का स्वभाव या संबंध का परिणाम नहीं बताती। D9 को D1 से अलग करके निर्णायक नहीं मानना चाहिए; दशा, गोचर, व्यक्तिगत परिस्थिति और दोनों व्यक्तियों की स्वतंत्रता महत्त्वपूर्ण हैं।",
    }
