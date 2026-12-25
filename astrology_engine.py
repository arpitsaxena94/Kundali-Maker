"""Vedic chart calculations for KundliMaker.

Conventions:
- Sidereal zodiac with Lahiri ayanamsha and Swiss Ephemeris.
- Mean lunar node for Rahu; Ketu is exactly opposite.
- Whole-sign houses for D1 and D9.
- 27 equal nakshatras and four padas per nakshatra.
- Vimshottari dates use a 365.2425-day year.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import math
from typing import Any

import swisseph as swe

from yoga_engine import detect_yogas
from interpretation_engine import interpret_d1
from strength_engine import planet_strength_details, calculate_graha_aspects, calculate_graha_friendships
from bhavesh_engine import analyze_bhavesh
from ashtakavarga_engine import calculate_ashtakavarga, calculate_shodhana
from dasha_timing_engine import build_dasha_life_area_timing
from d9_marriage_engine import analyze_d9_marriage
from transit_engine import calculate_transit_snapshot
from dasha_transit_engine import synthesize_dasha_transits
from pinda_engine import calculate_pinda
from astro_science_engine import calculate_astrological_science_metrics
from shadbala_engine import calculate_shadbala_indicators
from bhava_bala_engine import calculate_bhava_bala_indicators
from ashtakavarga_audit import audit_ashtakavarga
from d60_engine import build_d60_chart, analyze_d60
from divisional_engine import (
    build_divisional_chart, analyze_d7, analyze_d10,
    build_special_divisional_chart, analyze_d2, analyze_d3, analyze_d12,
    build_advanced_divisional_chart, analyze_d16, analyze_d20, analyze_d24,
    build_d30_chart, build_d40_d45_chart, analyze_d30, analyze_d40, analyze_d45,
)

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
NAVAMSHA_SPAN = 30.0 / 9.0
DAYS_PER_VIMSHOTTARI_YEAR = 365.2425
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


def navamsha_position(longitude: float) -> dict[str, Any]:
    """Map a sidereal longitude to its D9 sign using movable/fixed/dual rules."""
    normalized = float(longitude) % 360.0
    rashi_index = int(normalized // 30)
    degree_in_rashi = normalized - rashi_index * 30.0
    part = min(int(degree_in_rashi / NAVAMSHA_SPAN), 8)

    # Movable signs start from themselves, fixed signs from the 9th,
    # and dual signs from the 5th sign of the zodiac.
    modality_offset = (0, 8, 4)[rashi_index % 3]
    navamsha_sign_index = (rashi_index + modality_offset + part) % 12
    degree_in_navamsha = (degree_in_rashi % NAVAMSHA_SPAN) * 9.0
    return {
        "sign": SIGNS[navamsha_sign_index],
        "sign_index": navamsha_sign_index,
        "sign_lord": SIGN_LORDS[navamsha_sign_index],
        "navamsha_number_in_rashi": part + 1,
        "degree": round(degree_in_navamsha, 6),
    }


def whole_sign_house(planet_sign_index: int, ascendant_sign_index: int) -> int:
    return ((planet_sign_index - ascendant_sign_index) % 12) + 1


def calculate_vimshottari_dasha(
    moon_longitude: float,
    birth_datetime: datetime,
) -> dict[str, Any]:
    """Calculate birth balance and the nine sequential mahadasha date ranges."""
    if birth_datetime.tzinfo is None or birth_datetime.utcoffset() is None:
        raise ChartInputError("birth_datetime must be timezone-aware for dasha calculation")
    birth_utc = birth_datetime.astimezone(timezone.utc)
    normalized = float(moon_longitude) % 360.0
    nak_index = min(int(normalized / NAKSHATRA_SPAN), 26)
    nak_start = nak_index * NAKSHATRA_SPAN
    traversed_fraction = (normalized - nak_start) / NAKSHATRA_SPAN
    first_lord_index = nak_index % 9
    first_lord_years = VIMSHOTTARI_YEARS[first_lord_index]
    elapsed_days = traversed_fraction * first_lord_years * DAYS_PER_VIMSHOTTARI_YEAR
    remaining_days = (1.0 - traversed_fraction) * first_lord_years * DAYS_PER_VIMSHOTTARI_YEAR
    period_start = birth_utc - timedelta(days=elapsed_days)

    periods = []
    cursor = period_start
    for offset in range(9):
        lord_index = (first_lord_index + offset) % 9
        years = VIMSHOTTARI_YEARS[lord_index]
        end = cursor + timedelta(days=years * DAYS_PER_VIMSHOTTARI_YEAR)
        antar_periods = []
        antar_cursor = cursor
        for antar_offset in range(9):
            antar_index = (lord_index + antar_offset) % 9
            antar_lord = VIMSHOTTARI_LORDS[antar_index]
            antar_years = years * VIMSHOTTARI_YEARS[antar_index] / 120.0
            antar_end = antar_cursor + timedelta(days=antar_years * DAYS_PER_VIMSHOTTARI_YEAR)
            antar_periods.append({
                "lord": antar_lord,
                "duration_years": round(antar_years, 8),
                "start_date": antar_cursor.isoformat(),
                "end_date": antar_end.isoformat(),
            })
            antar_cursor = antar_end
        periods.append({
            "lord": VIMSHOTTARI_LORDS[lord_index],
            "duration_years": years,
            "start_date": cursor.isoformat(),
            "end_date": end.isoformat(),
            "remaining_at_birth_days": round(remaining_days, 3) if offset == 0 else None,
            "antardasha_periods": antar_periods,
        })
        cursor = end

    now = datetime.now(timezone.utc)
    active_maha = next((p for p in periods
        if datetime.fromisoformat(p["start_date"]) <= now < datetime.fromisoformat(p["end_date"])), None)
    active_antar = None
    if active_maha:
        active_antar = next((p for p in active_maha["antardasha_periods"]
            if datetime.fromisoformat(p["start_date"]) <= now < datetime.fromisoformat(p["end_date"])), None)

    return {
        "system": "Vimshottari",
        "year_length_days": DAYS_PER_VIMSHOTTARI_YEAR,
        "as_of_utc": now.isoformat(),
        "active_mahadasha": active_maha["lord"] if active_maha else None,
        "active_antardasha": active_antar["lord"] if active_antar else None,
        "birth_nakshatra": NAKSHATRAS[nak_index],
        "birth_nakshatra_lord": VIMSHOTTARI_LORDS[first_lord_index],
        "elapsed_fraction_of_birth_nakshatra": round(traversed_fraction, 8),
        "balance_at_birth": {
            "mahadasha_lord": VIMSHOTTARI_LORDS[first_lord_index],
            "total_years": first_lord_years,
            "elapsed_days": round(elapsed_days, 3),
            "remaining_days": round(remaining_days, 3),
            "ends_at": (birth_utc + timedelta(days=remaining_days)).isoformat(),
        },
        "mahadasha_periods": periods,
    }


def _build_birth_time_samples(
    birth_utc: datetime, latitude: float, longitude: float
) -> list[dict[str, Any]]:
    """Compute shifted ascendant and planetary longitudes once for all sensitivity reports."""
    offsets = (-5, -2, -1, 1, 2, 5)
    swe.set_sid_mode(swe.SIDM_LAHIRI)
    samples = []
    flags = swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED
    for offset in offsets:
        shifted = birth_utc + timedelta(minutes=offset)
        hour = shifted.hour + shifted.minute / 60 + (
            shifted.second + shifted.microsecond / 1_000_000
        ) / 3600
        jd_ut = swe.julday(shifted.year, shifted.month, shifted.day, hour)
        _, ascmc = swe.houses_ex(jd_ut, latitude, longitude, b"P", swe.FLG_SIDEREAL)
        asc = zodiac_position(ascmc[0])
        planets = {}
        for name, body in PLANETS:
            values, _ = swe.calc_ut(jd_ut, body, flags)
            planets[name] = {
                "longitude": values[0] % 360.0,
                "retrograde": values[3] < 0,
            }
        planets["Ketu"] = {
            "longitude": (planets["Rahu"]["longitude"] + 180.0) % 360.0,
            "retrograde": True,
        }
        samples.append({"offset_minutes": offset, "ascendant": asc, "planets": planets})
    return samples


def calculate_d60_time_sensitivity(
    birth_utc: datetime,
    latitude: float,
    longitude: float,
    baseline_d60: dict[str, Any],
    time_samples: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compare D60 placements after small birth-time shifts; this is sensitivity, not rectification."""
    baseline = {"Ascendant": baseline_d60["ascendant"], **baseline_d60["planets"]}
    active_time_samples = time_samples if time_samples is not None else _build_birth_time_samples(birth_utc, latitude, longitude)
    samples = []
    for shifted_sample in active_time_samples:
        offset = shifted_sample["offset_minutes"]
        asc = shifted_sample["ascendant"]
        shifted_planets = shifted_sample["planets"]
        sample = build_d60_chart(asc, shifted_planets)
        current = {"Ascendant": sample["ascendant"], **sample["planets"]}
        changed = []
        for name, base_position in baseline.items():
            position = current[name]
            if (
                position["sign_index"] != base_position["sign_index"]
                or position["division_part"] != base_position["division_part"]
                or position["shashtiamsha_number"] != base_position["shashtiamsha_number"]
            ):
                changed.append(name)
        samples.append({
            "offset_minutes": offset,
            "changed_count": len(changed),
            "changed_positions": changed,
        })
    return {
        "tested_offsets_minutes": [sample["offset_minutes"] for sample in active_time_samples],
        "samples": samples,
        "note": (
            "यह रिपोर्ट दिए गए जन्म-समय के आसपास D60 की गणितीय संवेदनशीलता दिखाती है; "
            "यह सही जन्म-समय तय नहीं करती। बदलाव न दिखना भी जन्म-समय की शुद्धता का प्रमाण नहीं है।"
        ),
    }


def calculate_d1_d9_time_sensitivity(
    birth_utc: datetime,
    latitude: float,
    longitude: float,
    baseline_ascendant: dict[str, Any],
    baseline_planets: dict[str, Any],
    baseline_nav_ascendant: dict[str, Any],
    baseline_nav_planets: dict[str, Any],
    time_samples: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compare D1 and D9 placements around the recorded birth time."""
    active_time_samples = time_samples if time_samples is not None else _build_birth_time_samples(birth_utc, latitude, longitude)
    samples = []
    for shifted_sample in active_time_samples:
        offset = shifted_sample["offset_minutes"]
        asc = shifted_sample["ascendant"]
        shifted_longitudes = {
            name: values["longitude"] for name, values in shifted_sample["planets"].items()
        }

        d1_changed, d9_changed = [], []
        for name, base in {"Ascendant": baseline_ascendant, **baseline_planets}.items():
            longitude_value = asc["longitude"] if name == "Ascendant" else shifted_longitudes[name]
            house = 1 if name == "Ascendant" else whole_sign_house(
                zodiac_position(longitude_value)["sign_index"], asc["sign_index"]
            )
            if name == "Ascendant":
                changed = asc["sign_index"] != base["sign_index"]
            else:
                shifted_position = zodiac_position(longitude_value)
                changed = (
                    shifted_position["sign_index"] != base["sign_index"]
                    or house != base["house"]
                )
            if changed:
                d1_changed.append(name)

        nav_asc = navamsha_position(asc["longitude"])
        for name, base in {"Ascendant": baseline_nav_ascendant, **baseline_nav_planets}.items():
            longitude_value = asc["longitude"] if name == "Ascendant" else shifted_longitudes[name]
            shifted_position = navamsha_position(longitude_value)
            house = 1 if name == "Ascendant" else whole_sign_house(
                shifted_position["sign_index"], nav_asc["sign_index"]
            )
            if (
                shifted_position["sign_index"] != base["sign_index"]
                or shifted_position["navamsha_number_in_rashi"] != base["navamsha_number_in_rashi"]
                or (name != "Ascendant" and house != base["house"])
            ):
                d9_changed.append(name)

        samples.append({
            "offset_minutes": offset,
            "d1_changed_count": len(d1_changed),
            "d1_changed_positions": d1_changed,
            "d9_changed_count": len(d9_changed),
            "d9_changed_positions": d9_changed,
        })
    return {
        "tested_offsets_minutes": [sample["offset_minutes"] for sample in active_time_samples],
        "samples": samples,
        "note": (
            "यह रिपोर्ट दर्ज जन्म-समय के आसपास D1 और D9 की गणितीय संवेदनशीलता दिखाती है; "
            "यह जन्म-समय सुधार या जीवन-घटनाओं का प्रमाण नहीं है।"
        ),
    }


def calculate_divisional_time_sensitivity(
    birth_utc: datetime,
    latitude: float,
    longitude: float,
    baseline_charts: dict[str, dict[str, Any]],
    time_samples: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compare all supported non-D9/non-D60 vargas at nearby birth times."""
    divisions = {
        "D2": lambda asc, planets: build_special_divisional_chart(asc, planets, 2),
        "D3": lambda asc, planets: build_special_divisional_chart(asc, planets, 3),
        "D7": lambda asc, planets: build_divisional_chart(asc, planets, 7, 6),
        "D10": lambda asc, planets: build_divisional_chart(asc, planets, 10, 8),
        "D12": lambda asc, planets: build_special_divisional_chart(asc, planets, 12),
        "D16": lambda asc, planets: build_advanced_divisional_chart(asc, planets, 16),
        "D20": lambda asc, planets: build_advanced_divisional_chart(asc, planets, 20),
        "D24": lambda asc, planets: build_advanced_divisional_chart(asc, planets, 24),
        "D30": build_d30_chart,
        "D40": lambda asc, planets: build_d40_d45_chart(asc, planets, 40),
        "D45": lambda asc, planets: build_d40_d45_chart(asc, planets, 45),
    }
    active_time_samples = time_samples if time_samples is not None else _build_birth_time_samples(birth_utc, latitude, longitude)
    samples = []
    for shifted_sample in active_time_samples:
        offset = shifted_sample["offset_minutes"]
        asc = shifted_sample["ascendant"]
        planets = shifted_sample["planets"]
        division_changes = {}
        total_changes = 0
        for division, builder in divisions.items():
            current = builder(asc, planets)
            baseline = baseline_charts[division]
            changed = []
            for name, base in {"Ascendant": baseline["ascendant"], **baseline["planets"]}.items():
                pos = current["ascendant"] if name == "Ascendant" else current["planets"][name]
                if (
                    pos["sign_index"] != base["sign_index"]
                    or pos.get("division_part") != base.get("division_part")
                    or (name != "Ascendant" and pos.get("house") != base.get("house"))
                ):
                    changed.append(name)
            division_changes[division] = {
                "changed_count": len(changed),
                "changed_positions": changed,
            }
            total_changes += len(changed)
        samples.append({
            "offset_minutes": offset,
            "total_changed_positions": total_changes,
            "divisions": division_changes,
        })
    return {
        "divisions": list(divisions.keys()),
        "tested_offsets_minutes": [sample["offset_minutes"] for sample in active_time_samples],
        "samples": samples,
        "note": (
            "यह परीक्षण दर्ज समय के आसपास 11 वर्ग कुंडलियों की गणितीय संवेदनशीलता दिखाता है; "
            "यह जन्म-समय सुधार या किसी जीवन-घटना की पुष्टि नहीं करता।"
        ),
    }


def calculate_chart(
    birth_datetime: str,
    latitude: float,
    longitude: float,
) -> dict[str, Any]:
    """Calculate D1, D9/Navamsha and Vimshottari mahadasha from birth details."""
    try:
        lat = float(latitude)
        lon = float(longitude)
    except (TypeError, ValueError) as exc:
        raise ChartInputError("latitude and longitude must be numeric") from exc
    if not math.isfinite(lat) or not (-90 <= lat <= 90):
        raise ChartInputError("latitude must be a finite number between -90 and 90")
    if not math.isfinite(lon) or not (-180 <= lon <= 180):
        raise ChartInputError("longitude must be a finite number between -180 and 180")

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

    longitudes: dict[str, float] = {}
    planets: dict[str, Any] = {}
    for name, body in PLANETS:
        values, _ = swe.calc_ut(jd_ut, body, flags)
        longitudes[name] = values[0] % 360.0
        position = zodiac_position(values[0])
        position["retrograde"] = values[3] < 0
        position["longitude_speed_deg_day"] = float(values[3])
        position["distance_au"] = float(values[2])
        position["house"] = whole_sign_house(position["sign_index"], asc_sign)
        planets[name] = position

    longitudes["Ketu"] = (longitudes["Rahu"] + 180.0) % 360.0
    ketu = zodiac_position(longitudes["Ketu"])
    ketu["retrograde"] = True
    ketu["longitude_speed_deg_day"] = -float(planets["Rahu"]["longitude_speed_deg_day"])
    ketu["distance_au"] = planets["Rahu"]["distance_au"]
    ketu["house"] = whole_sign_house(ketu["sign_index"], asc_sign)
    planets["Ketu"] = ketu

    nav_asc = navamsha_position(ascendant["longitude"])
    nav_planets = {}
    for name, longitude_value in longitudes.items():
        nav_position = navamsha_position(longitude_value)
        nav_position["house"] = whole_sign_house(
            nav_position["sign_index"], nav_asc["sign_index"]
        )
        nav_planets[name] = nav_position

    saptamsha_d7 = build_divisional_chart(ascendant, {name: {**position, "longitude": longitudes[name]} for name, position in planets.items()}, 7, 6)
    dashamsha_d10 = build_divisional_chart(ascendant, {name: {**position, "longitude": longitudes[name]} for name, position in planets.items()}, 10, 8)
    d7_analysis = analyze_d7(saptamsha_d7)
    d10_analysis = analyze_d10(dashamsha_d10)
    hora_d2 = build_special_divisional_chart(ascendant, {name: {**position, "longitude": longitudes[name]} for name, position in planets.items()}, 2)
    drekkana_d3 = build_special_divisional_chart(ascendant, {name: {**position, "longitude": longitudes[name]} for name, position in planets.items()}, 3)
    dwadashamsha_d12 = build_special_divisional_chart(ascendant, {name: {**position, "longitude": longitudes[name]} for name, position in planets.items()}, 12)
    d2_analysis = analyze_d2(hora_d2)
    d3_analysis = analyze_d3(drekkana_d3)
    d12_analysis = analyze_d12(dwadashamsha_d12)
    shodashamsha_d16 = build_advanced_divisional_chart(ascendant, {name: {**position, "longitude": longitudes[name]} for name, position in planets.items()}, 16)
    vimshamsha_d20 = build_advanced_divisional_chart(ascendant, {name: {**position, "longitude": longitudes[name]} for name, position in planets.items()}, 20)
    siddhamsha_d24 = build_advanced_divisional_chart(ascendant, {name: {**position, "longitude": longitudes[name]} for name, position in planets.items()}, 24)
    d16_analysis = analyze_d16(shodashamsha_d16)
    d20_analysis = analyze_d20(vimshamsha_d20)
    d24_analysis = analyze_d24(siddhamsha_d24)
    trimsamsha_d30 = build_d30_chart(ascendant, {name: {**position, "longitude": longitudes[name]} for name, position in planets.items()})
    khavedamsha_d40 = build_d40_d45_chart(ascendant, {name: {**position, "longitude": longitudes[name]} for name, position in planets.items()}, 40)
    akshavedamsha_d45 = build_d40_d45_chart(ascendant, {name: {**position, "longitude": longitudes[name]} for name, position in planets.items()}, 45)
    d30_analysis = analyze_d30(trimsamsha_d30)
    d40_analysis = analyze_d40(khavedamsha_d40)
    d45_analysis = analyze_d45(akshavedamsha_d45)
    shashtiamsha_d60 = build_d60_chart(
        ascendant,
        {name: {**position, "longitude": longitudes[name]} for name, position in planets.items()}
    )
    d60_analysis = analyze_d60(shashtiamsha_d60)
    birth_time_samples = _build_birth_time_samples(utc_birth, lat, lon)
    d60_time_sensitivity = calculate_d60_time_sensitivity(
        utc_birth, lat, lon, shashtiamsha_d60, birth_time_samples
    )
    d1_d9_time_sensitivity = calculate_d1_d9_time_sensitivity(
        utc_birth, lat, lon, ascendant, planets, nav_asc, nav_planets, birth_time_samples
    )
    divisional_time_sensitivity = calculate_divisional_time_sensitivity(
        utc_birth, lat, lon, {
            "D2": hora_d2, "D3": drekkana_d3, "D7": saptamsha_d7,
            "D10": dashamsha_d10, "D12": dwadashamsha_d12,
            "D16": shodashamsha_d16, "D20": vimshamsha_d20,
            "D24": siddhamsha_d24, "D30": trimsamsha_d30,
            "D40": khavedamsha_d40, "D45": akshavedamsha_d45,
        }, birth_time_samples
    )

    moon_longitude = longitudes["Moon"]
    dasha = calculate_vimshottari_dasha(moon_longitude, utc_birth)
    astrological_science = calculate_astrological_science_metrics(planets, dasha)
    strength_details = planet_strength_details(planets)
    graha_aspects = calculate_graha_aspects(planets)
    graha_friendships = calculate_graha_friendships(planets)
    bhavesh_analysis = analyze_bhavesh(ascendant, planets, strength_details, graha_aspects)
    ashtakavarga = calculate_ashtakavarga(
        {name: position["sign_index"] for name, position in planets.items()}, asc_sign
    )
    ashtakavarga_shodhana = calculate_shodhana(
        ashtakavarga, {name: position["sign_index"] for name, position in planets.items()}
    )
    ashtakavarga_pinda = calculate_pinda(
        ashtakavarga_shodhana,
        {name: position["sign_index"] for name, position in planets.items()}
    )
    shadbala_indicators = calculate_shadbala_indicators(planets, ascmc[0], ascmc[1])
    bhava_bala_indicators = calculate_bhava_bala_indicators(
        ascendant, planets, shadbala_indicators, ashtakavarga, graha_aspects
    )
    ashtakavarga_audit = audit_ashtakavarga(
        ashtakavarga, ashtakavarga_shodhana, ashtakavarga_pinda
    )
    dasha_life_timing = build_dasha_life_area_timing(dasha, bhavesh_analysis, planets)
    d9_marriage = analyze_d9_marriage(ascendant, planets, {
        "ascendant": nav_asc, "planets": nav_planets
    }, strength_details)
    transit_snapshot = calculate_transit_snapshot(ascendant, planets)
    dasha_transit_synthesis = synthesize_dasha_transits(
        dasha, transit_snapshot, bhavesh_analysis
    )

    return {
        "system": {
            "zodiac": "sidereal",
            "ayanamsha": "Lahiri",
            "house_system": "Whole Sign",
            "lunar_node": "Mean Node",
            "nakshatra_system": "27 equal nakshatras, 4 padas each",
            "navamsha_method": "Parashara movable/fixed/dual sign sequence",
            "vimshottari_sequence": list(zip(VIMSHOTTARI_LORDS, VIMSHOTTARI_YEARS)),
            "vimshottari_year_length_days": DAYS_PER_VIMSHOTTARI_YEAR,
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
        "yogas_d1": detect_yogas(ascendant, planets),
        "interpretation_d1": interpret_d1(ascendant, planets),
        "planetary_strength_d1": strength_details,
        "graha_aspects_d1": graha_aspects,
        "graha_friendships_d1": graha_friendships,
        "bhavesh_analysis_d1": bhavesh_analysis,
        "ashtakavarga_d1": ashtakavarga,
        "ashtakavarga_shodhana_d1": ashtakavarga_shodhana,
        "ashtakavarga_pinda_d1": ashtakavarga_pinda,
        "shadbala_indicators_d1": shadbala_indicators,
        "bhava_bala_indicators_d1": bhava_bala_indicators,
        "ashtakavarga_audit_d1": ashtakavarga_audit,
        "dasha_life_area_timing": dasha_life_timing,
        "marriage_analysis_d1_d9": d9_marriage,
        "transit_snapshot": transit_snapshot,
        "dasha_transit_synthesis": dasha_transit_synthesis,
        "navamsha_d9": {
            "ascendant": nav_asc,
            "planets": nav_planets,
        },
        "saptamsha_d7": saptamsha_d7,
        "saptamsha_analysis_d7": d7_analysis,
        "dashamsha_d10": dashamsha_d10,
        "dashamsha_analysis_d10": d10_analysis,
        "hora_d2": hora_d2,
        "hora_analysis_d2": d2_analysis,
        "drekkana_d3": drekkana_d3,
        "drekkana_analysis_d3": d3_analysis,
        "dwadashamsha_d12": dwadashamsha_d12,
        "dwadashamsha_analysis_d12": d12_analysis,
        "shodashamsha_d16": shodashamsha_d16,
        "shodashamsha_analysis_d16": d16_analysis,
        "vimshamsha_d20": vimshamsha_d20,
        "vimshamsha_analysis_d20": d20_analysis,
        "siddhamsha_d24": siddhamsha_d24,
        "siddhamsha_analysis_d24": d24_analysis,
        "trimsamsha_d30": trimsamsha_d30,
        "trimsamsha_analysis_d30": d30_analysis,
        "khavedamsha_d40": khavedamsha_d40,
        "khavedamsha_analysis_d40": d40_analysis,
        "akshavedamsha_d45": akshavedamsha_d45,
        "akshavedamsha_analysis_d45": d45_analysis,
        "shashtiamsha_d60": shashtiamsha_d60,
        "shashtiamsha_analysis_d60": d60_analysis,
        "d60_time_sensitivity": d60_time_sensitivity,
        "d1_d9_time_sensitivity": d1_d9_time_sensitivity,
        "divisional_time_sensitivity": divisional_time_sensitivity,
        "vimshottari_dasha": dasha,
        "astrological_science_d1": astrological_science,
    }
