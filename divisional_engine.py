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
    part = min(int(((value % 30.0) + 1e-10) / part_width), division - 1)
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
    part = min(int((degree_in_rashi + 1e-10) / width), division - 1)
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
    # Keep exact theoretical boundaries in the next segment despite float representation.
    part = min(int((degree_in_rashi + 1e-10) / width), division - 1)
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


def divisional_sign_d30(longitude: float) -> dict:
    """Parashari Trimsamsha: five unequal parts with fixed destination signs."""
    value = float(longitude) % 360.0
    rashi = int(value // 30.0)
    degree = value % 30.0
    odd_parts = ((5.0, 0), (5.0, 10), (8.0, 8), (7.0, 2), (5.0, 6))
    even_parts = ((5.0, 1), (7.0, 5), (8.0, 11), (5.0, 9), (5.0, 7))
    parts = odd_parts if rashi % 2 == 0 else even_parts
    cursor = 0.0
    for number, (width, sign_index) in enumerate(parts, start=1):
        if degree < cursor + width - 1e-10 or number == 5:
            within = (degree - cursor) * (30.0 / width)
            return {"sign": SIGNS[sign_index], "sign_index": sign_index,
                    "sign_lord": LORDS[sign_index], "division_part": number,
                    "degree": round(within, 6), "part_width_degrees": width}
        cursor += width
    raise AssertionError("D30 segment lookup failed")


def build_d30_chart(ascendant: dict, planets: dict) -> dict:
    asc = divisional_sign_d30(ascendant["longitude"])
    grahas = {}
    for name, position in planets.items():
        item = divisional_sign_d30(position["longitude"])
        item["house"] = ((item["sign_index"] - asc["sign_index"]) % 12) + 1
        item["retrograde"] = bool(position.get("retrograde", False))
        grahas[name] = item
    return {"division": "D30", "ascendant": asc, "planets": grahas,
            "method": "Parashari unequal Trimsamsha: odd signs 5/5/8/7/5 degrees; even signs reversed."}


def build_d40_d45_chart(ascendant: dict, planets: dict, division: int) -> dict:
    """Parashari Khavedamsha D40 and Akshavedamsha D45."""
    if division not in (40, 45):
        raise ValueError("Only D40 and D45 are supported")
    value_to_position = lambda longitude: _equal_varga_position(longitude, division)
    def convert(longitude):
        rashi, part, degree = value_to_position(longitude)
        if division == 40:
            start = 0 if rashi % 2 == 0 else 6  # odd Aries, even Libra
        else:
            start = (0, 4, 8)[rashi % 3]  # movable Aries, fixed Leo, dual Sagittarius
        sign_index = (start + part) % 12
        return {"sign": SIGNS[sign_index], "sign_index": sign_index,
                "sign_lord": LORDS[sign_index], "division_part": part + 1,
                "degree": round(degree, 6)}
    asc = convert(ascendant["longitude"])
    grahas = {}
    for name, position in planets.items():
        item = convert(position["longitude"])
        item["house"] = ((item["sign_index"] - asc["sign_index"]) % 12) + 1
        item["retrograde"] = bool(position.get("retrograde", False))
        grahas[name] = item
    methods = {40: "D40 Khavedamsha: odd signs count from Aries; even signs from Libra.",
               45: "D45 Akshavedamsha: movable Aries, fixed Leo, dual Sagittarius."}
    return {"division": f"D{division}", "ascendant": asc,
            "planets": grahas, "method": methods[division]}


def _equal_varga_position(longitude: float, division: int):
    value = float(longitude) % 360.0
    rashi = int(value // 30.0)
    within = value % 30.0
    width = 30.0 / division
    # Guard exact mathematical boundaries against binary-float underflow (e.g. D45 thirds).
    part = min(int((within + 1e-10) / width), division - 1)
    return rashi, part, (within - part * width) * division


def analyze_d30(chart: dict) -> dict:
    rows = [_house_row(chart, h, label) for h, label in
            ((1,"संघर्ष का स्वरूप"),(6,"चुनौतियाँ/रोग-ऋण"),(8,"अचानक परिवर्तन"),(12,"हानि/त्याग"))]
    return {"focus_houses": rows, "note":
            "D30 पारंपरिक रूप से कठिनाइयों और कमजोर पक्षों के संकेतों के लिए पढ़ा जाता है; यह बीमारी, दुर्घटना या दुर्भाग्य की भविष्यवाणी अथवा निदान नहीं है।"}


def analyze_d40(chart: dict) -> dict:
    rows = [_house_row(chart, h, label) for h, label in
            ((1,"समग्र प्रभाव"),(4,"मातृवंश/परंपरा"),(9,"पितृवंश/धर्म"),(12,"वंशगत संस्कार"))]
    return {"focus_houses": rows, "note":
            "D40 को परंपरागत रूप से शुभ-अशुभ प्रभावों और मातृवंशीय संकेतों के संदर्भ में देखा जाता है; अकेले इससे निष्कर्ष न निकालें।"}


def analyze_d45(chart: dict) -> dict:
    rows = [_house_row(chart, h, label) for h, label in
            ((1,"स्वभाव/चरित्र"),(4,"आंतरिक संस्कार"),(9,"धर्म/नीति"),(10,"आचरण/कर्तव्य"))]
    return {"focus_houses": rows, "note":
            "D45 पारंपरिक रूप से चरित्र और आंतरिक प्रवृत्तियों के संकेत देता है; इसे D1 और अन्य वर्गों के साथ सावधानी से समझें।"}
