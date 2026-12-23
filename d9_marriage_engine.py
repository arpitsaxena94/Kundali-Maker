"""Traditional D9 marriage/partnership factors; descriptive, not predictive."""
from __future__ import annotations

SIGNS = ("Aries","Taurus","Gemini","Cancer","Leo","Virgo","Libra","Scorpio","Sagittarius","Capricorn","Aquarius","Pisces")
LORDS = ("Mars","Venus","Mercury","Moon","Sun","Mercury","Venus","Mars","Jupiter","Saturn","Saturn","Jupiter")
HINDI = {"Sun":"सूर्य","Moon":"चंद्र","Mars":"मंगल","Mercury":"बुध","Jupiter":"गुरु","Venus":"शुक्र","Saturn":"शनि","Rahu":"राहु","Ketu":"केतु"}
ASPECTS = {"Mars":(4,7,8),"Jupiter":(5,7,9),"Saturn":(3,7,10)}
CLASSICAL = ("Sun","Moon","Mars","Mercury","Jupiter","Venus","Saturn")


def analyze_d9_marriage(d1_ascendant: dict, d1_planets: dict, d9: dict) -> dict:
    """Summarize D1 and D9 seventh-house structure and relationship significators."""
    d1_asc = int(d1_ascendant["sign_index"])
    d9_asc = int(d9["ascendant"]["sign_index"])
    d1_seventh = (d1_asc + 6) % 12
    d9_seventh = (d9_asc + 6) % 12
    d1_lord = LORDS[d1_seventh]
    d9_lord = LORDS[d9_seventh]
    d1_occupants = sorted(n for n,p in d1_planets.items() if int(p["sign_index"]) == d1_seventh)
    d9_occupants = sorted(n for n,p in d9["planets"].items() if int(p["sign_index"]) == d9_seventh)

    def aspects_to(sign_index: int, chart: dict) -> list[str]:
        found = []
        for name in CLASSICAL:
            pos = chart.get(name)
            if not pos:
                continue
            source = int(pos["sign_index"])
            offsets = ASPECTS.get(name, (7,))
            if any((source + offset - 1) % 12 == sign_index for offset in offsets):
                found.append(name)
        return found

    d1_aspects = aspects_to(d1_seventh, d1_planets)
    d9_aspects = aspects_to(d9_seventh, d9["planets"])
    d1_lord_pos = d1_planets[d1_lord]
    d9_lord_pos = d9["planets"][d9_lord]
    venus_d1 = d1_planets["Venus"]
    venus_d9 = d9["planets"]["Venus"]
    jupiter_d1 = d1_planets["Jupiter"]
    jupiter_d9 = d9["planets"]["Jupiter"]

    factors = [
      {"name":"D1 सप्तम भाव","sign":SIGNS[d1_seventh],"lord":d1_lord,
       "lord_house":d1_lord_pos["house"],"occupants":d1_occupants,"aspected_by":d1_aspects},
      {"name":"D9 सप्तम भाव","sign":SIGNS[d9_seventh],"lord":d9_lord,
       "lord_house":d9_lord_pos["house"],"occupants":d9_occupants,"aspected_by":d9_aspects},
      {"name":"शुक्र — संबंध कारक","d1_sign":venus_d1["sign"],"d1_house":venus_d1["house"],
       "d9_sign":venus_d9["sign"],"d9_house":venus_d9["house"]},
      {"name":"गुरु — पारंपरिक सहायक कारक","d1_sign":jupiter_d1["sign"],"d1_house":jupiter_d1["house"],
       "d9_sign":jupiter_d9["sign"],"d9_house":jupiter_d9["house"]},
      {"name":"D1 सप्तमेश","planet":d1_lord,"d1_sign":d1_lord_pos["sign"],
       "d1_house":d1_lord_pos["house"],"d9_sign":d9_lord_pos["sign"],
       "d9_house":d9_lord_pos["house"]},
      {"name":"D9 सप्तमेश","planet":d9_lord,"d9_sign":d9_lord_pos["sign"],
       "d9_house":d9_lord_pos["house"]},
    ]
    return {
      "method":"D1 seventh house/lord with D9 seventh house/lord and Venus/Jupiter placements; whole-sign houses.",
      "d1_seventh_house":{"sign":SIGNS[d1_seventh],"sign_index":d1_seventh,"lord":d1_lord,
                          "lord_house":d1_lord_pos["house"],"occupants":d1_occupants,"aspected_by":d1_aspects},
      "d9_seventh_house":{"sign":SIGNS[d9_seventh],"sign_index":d9_seventh,"lord":d9_lord,
                          "lord_house":d9_lord_pos["house"],"occupants":d9_occupants,"aspected_by":d9_aspects},
      "significators":{"Venus":{"d1":venus_d1,"d9":venus_d9},"Jupiter":{"d1":jupiter_d1,"d9":jupiter_d9}},
      "factors":factors,
      "interpretation_note":"यह विवाह/साझेदारी के पारंपरिक ज्योतिषीय कारकों का संरचनात्मक सार है। इससे विवाह की निश्चितता, तारीख, जीवनसाथी का स्वभाव या संबंध का परिणाम तय नहीं किया जा सकता। दशा, गोचर, देश-काल-परिस्थिति और दोनों व्यक्तियों की स्वतंत्रता महत्त्वपूर्ण हैं।",
    }
