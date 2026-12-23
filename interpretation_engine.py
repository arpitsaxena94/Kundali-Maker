"""Educational Hindi interpretation snippets for a Vedic D1 chart.

This module deliberately avoids deterministic predictions. It describes broad
traditional themes from whole-sign house placement and sign dignity only.
It does not calculate aspects, shadbala, combustion, avasthas or yogabala.
"""
from __future__ import annotations

HOUSE_THEMES = {
 1: ("स्वभाव और व्यक्तित्व", "आत्म-छवि, शरीर, पहल और जीवन-दृष्टि"),
 2: ("धन और वाणी", "बचत, परिवार, भोजन, वाणी और मूल्य"),
 3: ("पराक्रम और संवाद", "साहस, कौशल, लेखन, संचार और छोटे प्रयास"),
 4: ("सुख और गृह", "माता, घर, संपत्ति, शिक्षा और आंतरिक संतोष"),
 5: ("बुद्धि और सृजन", "अध्ययन, रचनात्मकता, संतान और निर्णय क्षमता"),
 6: ("सेवा और चुनौतियाँ", "ऋण, रोग, प्रतियोगिता, अनुशासन और सेवा"),
 7: ("साझेदारी", "विवाह, व्यावसायिक साझेदारी और सार्वजनिक व्यवहार"),
 8: ("परिवर्तन और शोध", "गहन अध्ययन, साझा संसाधन, गोपनीयता और परिवर्तन"),
 9: ("धर्म और भाग्य", "गुरु, उच्च शिक्षा, दर्शन, यात्रा और सिद्धांत"),
 10: ("कर्म और प्रतिष्ठा", "करियर, जिम्मेदारी, कर्म और सामाजिक भूमिका"),
 11: ("लाभ और नेटवर्क", "आय, मित्र-वृत्त, उपलब्धियाँ और बड़े लक्ष्य"),
 12: ("व्यय और मोक्ष", "खर्च, विश्राम, एकांत, विदेश और आध्यात्मिकता"),
}
PLANET_THEMES = {
 "Sun": ("सूर्य", "आत्मविश्वास, नेतृत्व, पिता, पहचान और जिम्मेदारी"),
 "Moon": ("चंद्र", "मन, भावनाएँ, देखभाल, आदतें और जन-संपर्क"),
 "Mars": ("मंगल", "ऊर्जा, साहस, प्रतिस्पर्धा, तकनीकी क्षमता और क्रिया"),
 "Mercury": ("बुध", "बुद्धि, भाषा, व्यापार, विश्लेषण और सीखना"),
 "Jupiter": ("गुरु", "ज्ञान, मार्गदर्शन, विस्तार, नैतिकता और विश्वास"),
 "Venus": ("शुक्र", "संबंध, कला, सौंदर्य, सुविधा और सामंजस्य"),
 "Saturn": ("शनि", "अनुशासन, धैर्य, श्रम, सीमाएँ और दीर्घकालिक निर्माण"),
 "Rahu": ("राहु", "महत्त्वाकांक्षा, असामान्य रास्ते, नवीनता और तीव्र इच्छा"),
 "Ketu": ("केतु", "वैराग्य, सूक्ष्म निरीक्षण, अंतर्मुखता और अलग दृष्टि"),
}
SIGN_TONES = {
 "Aries":"पहल और तेजी", "Taurus":"स्थिरता और संसाधन", "Gemini":"जिज्ञासा और संवाद",
 "Cancer":"संवेदनशीलता और संरक्षण", "Leo":"अभिव्यक्ति और नेतृत्व", "Virgo":"विश्लेषण और व्यवस्था",
 "Libra":"संतुलन और सहयोग", "Scorpio":"गहराई और रूपांतरण", "Sagittarius":"दर्शन और विस्तार",
 "Capricorn":"व्यवहारिकता और संरचना", "Aquarius":"नवीन विचार और समूह", "Pisces":"कल्पना और करुणा",
}
SIGN_LORDS = ("Mars","Venus","Mercury","Moon","Sun","Mercury","Venus","Mars","Jupiter","Saturn","Saturn","Jupiter")


def interpret_d1(ascendant: dict, planets: dict) -> dict:
    """Return concise Hindi themes for each planet and each whole-sign house."""
    lagna_index = int(ascendant["sign_index"])
    lordship = {}
    for house in range(1, 13):
        lordship[house] = SIGN_LORDS[(lagna_index + house - 1) % 12]

    planetary_notes = []
    occupants = {house: [] for house in range(1, 13)}
    for key, position in planets.items():
        house = int(position["house"])
        occupants.setdefault(house, []).append(PLANET_THEMES.get(key, (key, ""))[0])
        hindi_name, theme = PLANET_THEMES.get(key, (key, ""))
        sign = position.get("sign", "")
        sign_tone = SIGN_TONES.get(sign, "अपनी विशिष्ट शैली")
        house_title, house_theme = HOUSE_THEMES[house]
        retro = " वक्री स्थिति" if position.get("retrograde") else ""
        planetary_notes.append({
            "planet": key,
            "name_hi": hindi_name,
            "house": house,
            "sign": sign,
            "title": f"{hindi_name} — भाव {house}: {house_title}",
            "summary": f"{theme} के विषय {sign_tone} के माध्यम से व्यक्त हो सकते हैं।",
            "context": f"यह स्थान {house_theme} से जुड़ा है।{retro}",
            "nakshatra": position.get("nakshatra", {}).get("name", ""),
            "pada": position.get("nakshatra", {}).get("pada"),
        })

    houses = []
    for house in range(1, 13):
        title, theme = HOUSE_THEMES[house]
        sign_index = (lagna_index + house - 1) % 12
        sign = ("Aries","Taurus","Gemini","Cancer","Leo","Virgo","Libra","Scorpio","Sagittarius","Capricorn","Aquarius","Pisces")[sign_index]
        lord = lordship[house]
        lord_position = planets.get(lord, {})
        lord_house = lord_position.get("house")
        occupants_hi = occupants.get(house, [])
        occupant_text = ", ".join(occupants_hi) if occupants_hi else "कोई ग्रह स्थित नहीं"
        lord_note = (f"भावेश {PLANET_THEMES.get(lord, (lord, ''))[0]} भाव {lord_house} में स्थित है।"
                     if lord_house else "भावेश की स्थिति उपलब्ध नहीं है।")
        houses.append({
            "house": house, "title": title, "sign": sign, "lord": lord,
            "occupants": occupants_hi, "summary": theme,
            "interpretation": f"{sign} राशि का भाव। {occupant_text}। {lord_note}",
        })

    return {
        "disclaimer": "ये पारंपरिक ज्योतिष के सामान्य संकेत हैं, निश्चित घटना या परिणाम की भविष्यवाणी नहीं। पूर्ण फलादेश के लिए दृष्टि, ग्रहबल, अस्त/वक्री अवस्था, दशा और वर्ग कुंडलियों का संयुक्त अध्ययन आवश्यक है।",
        "planetary_notes": planetary_notes,
        "house_notes": houses,
    }
