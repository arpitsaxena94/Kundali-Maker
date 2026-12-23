"""Parashari D7 (Saptamsha) and D10 (Dashamsha) divisional chart helpers."""
from __future__ import annotations

SIGNS = ("Aries","Taurus","Gemini","Cancer","Leo","Virgo","Libra","Scorpio","Sagittarius","Capricorn","Aquarius","Pisces")
LORDS = ("Mars","Venus","Mercury","Moon","Sun","Mercury","Venus","Mars","Jupiter","Saturn","Saturn","Jupiter")


def divisional_sign(longitude: float, division: int, even_sign_start: int) -> dict:
    """Return divisional sign. even_sign_start is 6 for D7, 8 for D10 (zero-based offset)."""
    if division not in (7, 10):
        raise ValueError("Only D7 and D10 are supported")
    value = float(longitude) % 360.0
    rashi = int(value // 30.0)
    part_width = 30.0 / division
    part = min(int((value % 30.0) / part_width), division - 1)
    start = rashi if rashi % 2 == 0 else (rashi + even_sign_start) % 12
    sign_index = (start + part) % 12
    degree = ((value % 30.0) - part * part_width) * division
    return {"sign": SIGNS[sign_index], "sign_index": sign_index,
            "sign_lord": LORDS[sign_index], "division_part": part + 1,
            "degree": round(degree, 6)}


def build_divisional_chart(ascendant: dict, planets: dict, division: int,
                           even_sign_start: int) -> dict:
    asc = divisional_sign(ascendant["longitude"], division, even_sign_start)
    grahas = {}
    for name, position in planets.items():
        item = divisional_sign(position["longitude"], division, even_sign_start)
        item["house"] = ((item["sign_index"] - asc["sign_index"]) % 12) + 1
        item["retrograde"] = bool(position.get("retrograde", False))
        grahas[name] = item
    return {"division": f"D{division}", "ascendant": asc, "planets": grahas,
            "method": ("Odd signs start from themselves; even signs start from the 7th sign."
                       if division == 7 else
                       "Odd signs start from themselves; even signs start from the 9th sign.")}


def _house_row(chart: dict, house: int, label: str) -> dict:
    sign_index = (chart["ascendant"]["sign_index"] + house - 1) % 12
    lord = LORDS[sign_index]
    lord_pos = chart["planets"][lord]
    occupants = sorted(name for name, pos in chart["planets"].items()
                       if pos["sign_index"] == sign_index)
    return {"house": house, "label": label, "sign": SIGNS[sign_index],
            "lord": lord, "lord_sign": lord_pos["sign"],
            "lord_house": lord_pos["house"], "occupants": occupants}


def analyze_d10(chart: dict) -> dict:
    rows = [_house_row(chart, h, label) for h, label in
            ((1,"कर्म-स्वरूप"),(2,"आय/संसाधन"),(6,"सेवा/प्रतिस्पर्धा"),
             (10,"मुख्य कर्म/पेशा"),(11,"लाभ/नेटवर्क"))]
    tenth = next(row for row in rows if row["house"] == 10)
    return {"focus_houses": rows, "tenth_house": tenth,
            "career_significators": {name: {"sign": chart["planets"][name]["sign"],
                "house": chart["planets"][name]["house"]}
                for name in ("Sun","Mercury","Jupiter","Saturn")},
            "note": "D10 पारंपरिक कर्म-संकेत देता है; पेशे का निश्चित परिणाम नहीं। D1, दशा, कौशल, शिक्षा और वास्तविक अवसरों के साथ पढ़ें।"}


def analyze_d7(chart: dict) -> dict:
    rows = [_house_row(chart, h, label) for h, label in
            ((2,"परिवार/वंश"),(5,"संतान/सृजन"),(9,"भाग्य/परंपरा"),(11,"वृद्धि/लाभ"))]
    fifth = next(row for row in rows if row["house"] == 5)
    return {"focus_houses": rows, "fifth_house": fifth,
            "jupiter": {"sign": chart["planets"]["Jupiter"]["sign"],
                        "house": chart["planets"]["Jupiter"]["house"]},
            "note": "D7 पारंपरिक संतान/सृजन विषयों का संकेतक है; यह गर्भधारण, संतान या स्वास्थ्य का निदान अथवा गारंटी नहीं। व्यक्तिगत और चिकित्सकीय परिस्थितियाँ निर्णायक हैं।"}
