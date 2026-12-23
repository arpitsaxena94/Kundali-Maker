"""Vedic chart calculations for KundliMaker.

Conventions:
- Sidereal zodiac with Lahiri ayanamsha.
- Swiss Ephemeris planetary positions.
- Mean lunar node for Rahu; Ketu is exactly opposite.
- Whole-sign houses counted from the Ascendant sign.
- 27 equal nakshatras and 4 padas per nakshatra.

The API accepts an ISO-8601 birth datetime with an explicit UTC offset. This
avoids guessing a timezone from latitude/longitude.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import swisseph as swe

SIGNS = (
    "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
    "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces",
)
SIGN_LORDS = (
    "Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury",
    "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter",
)
NAKSHATRAS = (
    "Ashwini", "Bharani", "Krittika", "Rohini", "Mrigashira", "Ardra",
    "Punarvasu", "Pushya", "Ashlesha", "Magha", "Purva Phalguni",
    "Uttara Phalguni", "Hasta", "Chitra", "Swati", "Vishakha",
    "Anuradha", "Jyeshtha", "Mula", "Purva Ashadha", "Uttara Ashadha",
    "Shravana", "Dhanishta", "Shatabhisha", "Purva Bhadrapada",
    "Uttara Bhadrapada", "Revati",
)
VIMSHOTTARI_LORDS = (
    "Ketu", "Venus", "Sun", "Moon", "Mars", "Rahu", "Jupiter", "Saturn", "Mercury",
)
VIMSHOTTARI_YEARS = (7, 20, 6, 10, 7, 18, 16, 19, 17)
NAKSHATRA_SPAN = 360.0 / 27.0
PADA_SPAN = NAKSHATRA_SPAN / 4.0
PLANETS = (
    ("Sun", swe.SUN),
    ("Moon", swe.MOON),
    ("Mars", swe.MARS),
    ("Mercury", swe.MERCURY),
    ("Jupiter", swe.JUPITER),
    ("Venus", swe.VENUS),
    ("Saturn", swe.SATURN),
    ("Rahu", swe.MEAN_NODE),
)


class ChartInputError(ValueError):
    """Raised when birth details are missing or invalid."""


def parse_birth_datetime(value: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ChartInputError("birth_datetime is required as ISO-8601 with timezone offset")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise ChartInputError("birth_datetime must be a valid ISO-8601 datetime") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ChartInputError("birth_datetime must include a timezone offset, e.g. +05:30")
    return parsed.astimezone(timezone.utc)


def nakshatra_position(longitude: float) -> dict[str, Any]:
    """Return the sidereal nakshatra, pada and Vimshottari lord for a longitude."""
    normalized = float(longitude) % 360.0
    nak_index = min(int(normalized / NAKSHATRA_SPAN), 26)
    within_nak = normalized - nak_index * NAKSHATRA_SPAN
    pada = min(int(within_nak / PADA_SPAN) + 1, 4)
    lord_index = nak_index % 9
    return {
        "name": NAKSHATRAS[nak_index],
        "number": nak_index + 1,
        "pada": pada,
        "lord": VIMSHOTTARI_LORDS[lord_index],
        "lord_years": VIMSHOTTARI_YEARS[lord_index],
        "longitude_within_nakshatra": round(within_nak, 6),
    }


def zodiac_position(longitude: float) -> dict[str, Any]:
    normalized = float(longitude) % 360.0
    sign_index = int(normalized // 30)
    degree_in_sign = normalized - sign_index * 30
    degree = int(degree_in_sign)
    minute_float = (degree_in_sign - degree) * 60
    minute = int(minute_float)
    second = (minute_float - minute) * 60
    return {
        "longitude": round(normalized, 6),
        "sign": SIGNS[sign_index],
        "sign_index": sign_index,
        "sign_lord": SIGN_LORDS[sign_index],
        "degree": degree,
        "minute": minute,
        "second": round(second, 2),
        "nakshatra": nakshatra_position(normalized),
    }


def whole_sign_house(planet_sign_index: int, ascendant_sign_index: int) -> int:
    return ((planet_sign_index - ascendant_sign_index) % 12) + 1


def calculate_chart(
    birth_datetime: str,
    latitude: float,
    longitude: float,
) -> dict[str, Any]:
    """Calculate a basic D1/Rashi chart from timezone-aware birth details."""
    try:
        lat = float(latitude)
        lon = float(longitude)
    except (TypeError, ValueError) as exc:
        raise ChartInputError("latitude and longitude must be numeric") from exc
    if not (-90 <= lat <= 90):
        raise ChartInputError("latitude must be between -90 and 90")
    if not (-180 <= lon <= 180):
        raise ChartInputError("longitude must be between -180 and 180")

    utc_birth = parse_birth_datetime(birth_datetime)
    hour = utc_birth.hour + utc_birth.minute / 60 + (
        utc_birth.second + utc_birth.microsecond / 1_000_000
    ) / 3600
    jd_ut = swe.julday(utc_birth.year, utc_birth.month, utc_birth.day, hour)

    swe.set_sid_mode(swe.SIDM_LAHIRI)
    flags = swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED

    _, ascmc = swe.houses_ex(jd_ut, lat, lon, b"P", swe.FLG_SIDEREAL)
    ascendant = zodiac_position(ascmc[0])
    asc_sign = ascendant["sign_index"]

    planets: dict[str, Any] = {}
    for name, body in PLANETS:
        values, _ = swe.calc_ut(jd_ut, body, flags)
        position = zodiac_position(values[0])
        position["retrograde"] = values[3] < 0
        position["house"] = whole_sign_house(position["sign_index"], asc_sign)
        planets[name] = position

    ketu = zodiac_position((planets["Rahu"]["longitude"] + 180.0) % 360.0)
    ketu["retrograde"] = True
    ketu["house"] = whole_sign_house(ketu["sign_index"], asc_sign)
    planets["Ketu"] = ketu

    return {
        "system": {
            "zodiac": "sidereal",
            "ayanamsha": "Lahiri",
            "house_system": "Whole Sign",
            "lunar_node": "Mean Node",
            "nakshatra_system": "27 equal nakshatras, 4 padas each",
            "vimshottari_sequence": list(zip(VIMSHOTTARI_LORDS, VIMSHOTTARI_YEARS)),
        },
        "birth": {
            "datetime_input": birth_datetime,
            "datetime_utc": utc_birth.isoformat(),
            "latitude": lat,
            "longitude": lon,
        },
        "ascendant": {
            **ascendant,
            "degree_text": f'{ascendant["degree"]:02d}° {ascendant["minute"]:02d}\' '
                           f'{ascendant["second"]:05.2f}"',
        },
        "planets": planets,
    }
