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


def divisional_sign_special(longitude: float, division: int) -> dict:
    """Parashari D2, D3 and D12 mappings."""
    if division not in (2, 3, 12):
        raise ValueError("Only D2, D3 and D12 are supported")
    value = float(longitude) % 360.0
    rashi = int(value // 30.0)
    degree_in_rashi = value % 30.0
    width = 30.0 / division
    part = min(int(degree_in_rashi / width), division - 1)
    if division == 2:
        # Hora: odd signs Leo then Cancer; even signs Cancer then Leo.
        if rashi % 2 == 0:
            sign_index = 4 if part == 0 else 3
        else:
            sign_index = 3 if part == 0 else 4
    elif division == 3:
        # Drekkana: sign itself, 5th, then 9th from the natal sign.
        sign_index = (rashi + (0, 4, 8)[part]) % 12
    else:
        # Dwadashamsha: twelve equal 2°30' parts, starting from natal sign.
        sign_index = (rashi + part) % 12
    degree = (degree_in_rashi - part * width) * division
    return {"sign": SIGNS[sign_index], "sign_index": sign_index,
            "sign_lord": LORDS[sign_index], "division_part": part + 1,
            "degree": round(degree, 6)}


def build_special_divisional_chart(ascendant: dict, planets: dict,
                                   division: int) -> dict:
    asc = divisional_sign_special(ascendant["longitude"], division)
    grahas = {}
    for name, position in planets.items():
        item = divisional_sign_special(position["longitude"], division)
        item["house"] = ((item["sign_index"] - asc["sign_index"]) % 12) + 1
        item["retrograde"] = bool(position.get("retrograde", False))
        grahas[name] = item
    methods = {
        2: "Hora: odd signs Leo/Cancer; even signs Cancer/Leo.",
        3: "Drekkana: sign itself, 5th sign, then 9th sign.",
        12: "Dwadashamsha: twelve equal parts counted from the natal sign.",
    }
    return {"division": f"D{division}", "ascendant": asc,
            "planets": grahas, "method": methods[division]}


def analyze_d2(chart: dict) -> dict:
    rows = [_house_row(chart, h, label) for h, label in
            ((2,"धन/संचय"),(11,"आय/लाभ"),(5,"बुद्धि/निवेश निर्णय"))]
    return {"focus_houses": rows, "note":
            "D2 पारंपरिक धन-संसाधन संकेत है; वास्तविक वित्तीय परिणाम आय, खर्च, निर्णय और परिस्थितियों पर निर्भर हैं।"}


def analyze_d3(chart: dict) -> dict:
    rows = [_house_row(chart, h, label) for h, label in
            ((3,"साहस/प्रयास"),(11,"नेटवर्क/बड़े भाई-बहन"),(1,"स्व-प्रयास"))]
    return {"focus_houses": rows, "note":
            "D3 पारंपरिक पराक्रम और सहोदर-संबंधी संकेत देता है; रिश्तों का निष्कर्ष केवल इस वर्ग से नहीं निकालना चाहिए।"}


def analyze_d12(chart: dict) -> dict:
    rows = [_house_row(chart, h, label) for h, label in
            ((1,"वंश/स्वभाव"),(4,"माता/गृह"),(9,"पिता/परंपरा"),(10,"कर्तव्य/वंशगत प्रभाव"))]
    return {"focus_houses": rows, "note":
            "D12 पारंपरिक माता-पिता और वंशगत विषयों का संकेतक है; इसे D1 तथा वास्तविक पारिवारिक संदर्भ के साथ समझें।"}


def divisional_sign_advanced(longitude: float, division: int) -> dict:
    """Parashari-style D16, D20 and D24 sign mappings."""
    if division not in (16, 20, 24):
        raise ValueError("Only D16, D20 and D24 are supported")
    value = float(longitude) % 360.0
    rashi = int(value // 30.0)
    degree_in_rashi = value % 30.0
    width = 30.0 / division
    part = min(int(degree_in_rashi / width), division - 1)
    if division == 24:
        # Siddhamsha: odd signs begin from Leo, even signs from Cancer.
        start = 4 if rashi % 2 == 0 else 3
    else:
        modality = rashi % 3  # movable, fixed, dual
        starts = {
            16: (0, 4, 8),   # D16: Aries, Leo, Sagittarius
            20: (0, 8, 4),   # D20: Aries, Sagittarius, Leo
        }
        start = starts[division][modality]
    sign_index = (start + part) % 12
    degree = (degree_in_rashi - part * width) * division
    return {"sign": SIGNS[sign_index], "sign_index": sign_index,
            "sign_lord": LORDS[sign_index], "division_part": part + 1,
            "degree": round(degree, 6)}


def build_advanced_divisional_chart(ascendant: dict, planets: dict,
                                    division: int) -> dict:
    asc = divisional_sign_advanced(ascendant["longitude"], division)
    grahas = {}
    for name, position in planets.items():
        item = divisional_sign_advanced(position["longitude"], division)
        item["house"] = ((item["sign_index"] - asc["sign_index"]) % 12) + 1
        item["retrograde"] = bool(position.get("retrograde", False))
        grahas[name] = item
    methods = {
        16: "D16 Shodashamsha: movable Aries, fixed Leo, dual Sagittarius.",
        20: "D20 Vimshamsha: movable Aries, fixed Sagittarius, dual Leo.",
        24: "D24 Siddhamsha: odd signs Leo, even signs Cancer.",
    }
    return {"division": f"D{division}", "ascendant": asc,
            "planets": grahas, "method": methods[division]}


def analyze_d16(chart: dict) -> dict:
    rows = [_house_row(chart, h, label) for h, label in
            ((1,"सुख का आधार"),(4,"वाहन/गृह-सुख"),(7,"सुविधाएँ/साझेदारी"),(12,"आराम/व्यय"))]
    return {"focus_houses": rows, "note":
            "D16 पारंपरिक सुख-सुविधा, वाहन और आराम के संकेतों के लिए देखा जाता है; वास्तविक परिणाम संसाधनों और परिस्थितियों पर निर्भर हैं।"}


def analyze_d20(chart: dict) -> dict:
    rows = [_house_row(chart, h, label) for h, label in
            ((1,"आध्यात्मिक प्रवृत्ति"),(5,"मंत्र/साधना"),(9,"धर्म/गुरु"),(12,"ध्यान/मोक्षाभिमुखता"))]
    return {"focus_houses": rows, "note":
            "D20 पारंपरिक साधना और आध्यात्मिक प्रवृत्ति के संकेत देता है; इसे व्यक्तिगत अनुभव और D1 के साथ समझें।"}


def analyze_d24(chart: dict) -> dict:
    rows = [_house_row(chart, h, label) for h, label in
            ((2,"वाणी/ज्ञान-संसाधन"),(4,"औपचारिक शिक्षा"),(5,"बुद्धि/अध्ययन"),(9,"उच्च शिक्षा/गुरु"))]
    return {"focus_houses": rows, "note":
            "D24 पारंपरिक शिक्षा और विद्या के संकेतों के लिए है; वास्तविक शैक्षणिक परिणाम प्रयास, अवसर और संस्थागत परिस्थितियों पर निर्भर हैं।"}
