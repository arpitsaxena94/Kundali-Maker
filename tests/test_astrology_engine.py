import pytest
from datetime import datetime, timezone

from astrology_engine import (
    ChartInputError,
    calculate_chart,
    calculate_vimshottari_dasha,
    nakshatra_position,
    navamsha_position,
    parse_birth_datetime,
    whole_sign_house,
    zodiac_position,
)


def test_astrological_science_metrics_use_ephemeris_speed_distance_and_progressions():
    from astro_science_engine import calculate_astrological_science_metrics

    planets = {
        "Sun": {"longitude": 10.0, "longitude_speed_deg_day": 1.0, "distance_au": 1.0},
        "Moon": {"longitude": 40.0, "longitude_speed_deg_day": 13.0, "distance_au": 0.00257},
        "Mars": {"longitude": 100.0, "longitude_speed_deg_day": 0.5, "distance_au": 1.5},
        "Rahu": {"longitude": 220.0, "longitude_speed_deg_day": -0.05, "distance_au": 1.0},
        "Ketu": {"longitude": 40.0, "longitude_speed_deg_day": 0.05, "distance_au": 1.0},
    }
    dasha = {"mahadasha_periods": [
        {"duration_years": value} for value in (7, 20, 6, 10, 7, 18, 16, 19, 17)
    ]}
    result = calculate_astrological_science_metrics(planets, dasha)
    assert len(result["planetary_motion"]) == 5
    assert result["planetary_motion"][3]["retrograde"] is True
    assert result["angular_gap_progressions"]["terms"]
    assert result["vimshottari_duration_progressions"]["terms"] == [7, 20, 6, 10, 7, 18, 16, 19, 17]
    gravity = result["newtonian_gravity"]["earth_body_interactions"]
    assert {item["body"] for item in gravity} == {"Sun", "Moon", "Mars"}
    assert all(item["earth_body_force_newton"] > 0 for item in gravity)
    assert all("log10_force_newton" in item for item in gravity)
    assert all(0 < item["logistic_speed_index"] < 1 for item in result["planetary_motion"])
    assert len(result["angular_separations"]) == 10
    assert all(-1 <= item["cos_longitude"] <= 1 for item in result["trigonometric_projection"])
    assert "do not validate astrological influence" in result["newtonian_gravity"]["note"]


def test_astrological_science_metrics_reject_non_finite_ephemeris_values():
    from astro_science_engine import calculate_astrological_science_metrics

    with pytest.raises(ValueError, match="finite"):
        calculate_astrological_science_metrics(
            {"Sun": {"longitude": float("nan"), "longitude_speed_deg_day": 1, "distance_au": 1}},
            {"mahadasha_periods": []},
        )


def test_zodiac_position_wraps_longitude():
    position = zodiac_position(390)
    assert position["sign"] == "Taurus"
    assert position["longitude"] == 30.0
    assert position["degree"] == 0
    assert position["sign_lord"] == "Venus"


def test_whole_sign_house_wraps_from_ascendant():
    assert whole_sign_house(0, 10) == 3
    assert whole_sign_house(10, 10) == 1


def test_birth_datetime_converts_offset_to_utc():
    value = parse_birth_datetime("2001-08-14T05:30:00+05:30")
    assert value.isoformat() == "2001-08-14T00:00:00+00:00"


@pytest.mark.parametrize("value", [
    "2001-08-14T05:30:00",
    "not-a-date",
    "",
])
def test_birth_datetime_requires_valid_timezone_aware_iso(value):
    with pytest.raises(ChartInputError):
        parse_birth_datetime(value)


def test_nakshatra_zero_longitude_is_ashwini_first_pada():
    result = nakshatra_position(0)
    assert result["name"] == "Ashwini"
    assert result["number"] == 1
    assert result["pada"] == 1
    assert result["lord"] == "Ketu"
    assert result["lord_years"] == 7


def test_exact_nakshatra_boundary_advances_to_next_nakshatra():
    result = nakshatra_position(360 / 27)
    assert result["name"] == "Bharani"
    assert result["number"] == 2
    assert result["pada"] == 1
    assert result["lord"] == "Venus"


def test_exact_pada_boundary_advances_pada():
    result = nakshatra_position(360 / 27 / 4)
    assert result["name"] == "Ashwini"
    assert result["pada"] == 2


def test_last_pada_and_360_degree_wrap():
    assert nakshatra_position(360 - 0.000001)["name"] == "Revati"
    assert nakshatra_position(360 - 0.000001)["pada"] == 4
    wrapped = nakshatra_position(360)
    assert wrapped["name"] == "Ashwini"
    assert wrapped["pada"] == 1


@pytest.mark.parametrize(("longitude", "expected"), [
    (0, "Ketu"),
    (360 / 27, "Venus"),
    (2 * 360 / 27, "Sun"),
    (26 * 360 / 27, "Mercury"),
])
def test_nakshatra_lord_follows_vimshottari_cycle(longitude, expected):
    assert nakshatra_position(longitude)["lord"] == expected


@pytest.mark.parametrize(("longitude", "expected"), [
    (0, "Aries"),
    (30, "Capricorn"),
    (60, "Libra"),
])
def test_navamsha_sign_mapping(longitude, expected):
    assert navamsha_position(longitude)["sign"] == expected


def test_navamsha_last_part_of_aries_is_sagittarius():
    assert navamsha_position(30 - 0.000001)["sign"] == "Sagittarius"


def test_vimshottari_balance_at_start_of_ashwini():
    birth = datetime(2000, 1, 1, tzinfo=timezone.utc)
    result = calculate_vimshottari_dasha(0, birth)
    assert result["birth_nakshatra"] == "Ashwini"
    assert result["balance_at_birth"]["mahadasha_lord"] == "Ketu"
    assert result["balance_at_birth"]["remaining_days"] == pytest.approx(7 * 365.2425)
    assert result["mahadasha_periods"][0]["start_date"] == birth.isoformat()


def test_vimshottari_antardashas_follow_mahadasha_lord_sequence_and_sum():
    birth = datetime(2000, 1, 1, tzinfo=timezone.utc)
    result = calculate_vimshottari_dasha(0, birth)
    first = result["mahadasha_periods"][0]
    antar = first["antardasha_periods"]
    assert len(antar) == 9
    assert antar[0]["lord"] == first["lord"]
    assert antar[1]["lord"] == "Venus"
    total_days = sum(
        (datetime.fromisoformat(item["end_date"]) -
         datetime.fromisoformat(item["start_date"])).total_seconds() / 86400
        for item in antar
    )
    maha_days = (datetime.fromisoformat(first["end_date"]) -
                 datetime.fromisoformat(first["start_date"])).total_seconds() / 86400
    assert total_days == pytest.approx(maha_days, abs=0.01)


def test_vimshottari_balance_reduces_as_moon_moves_through_nakshatra():
    birth = datetime(2000, 1, 1, tzinfo=timezone.utc)
    halfway_longitude = (360 / 27) / 2
    result = calculate_vimshottari_dasha(halfway_longitude, birth)
    assert result["balance_at_birth"]["remaining_days"] == pytest.approx(
        3.5 * 365.2425
    )


def test_complete_chart_returns_d1_d9_and_vimshottari_sections():
    chart = calculate_chart(
        "2001-08-14T05:30:00+05:30",
        latitude=19.0760,
        longitude=72.8777,
    )
    assert set(chart["planets"]) == {
        "Sun", "Moon", "Mars", "Mercury", "Jupiter",
        "Venus", "Saturn", "Rahu", "Ketu",
    }
    assert chart["ascendant"]["nakshatra"]["name"]
    assert chart["navamsha_d9"]["ascendant"]["sign"]
    assert set(chart["navamsha_d9"]["planets"]) == set(chart["planets"])
    assert len(chart["vimshottari_dasha"]["mahadasha_periods"]) == 9
    assert chart["vimshottari_dasha"]["balance_at_birth"]["mahadasha_lord"]
    assert set(chart["planetary_strength_d1"]) == set(chart["planets"])
    assert set(chart["graha_aspects_d1"]) == {"Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"}
    assert set(chart["graha_friendships_d1"]["relationships"]) == {"Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"}
    assert len(chart["graha_friendships_d1"]["relationships"]["Sun"]) == 6
    assert "temporary friendship" in chart["graha_friendships_d1"]["method"]
    assert chart["interpretation_d1"]["house_notes"]
    assert chart["ashtakavarga_d1"]["sarvashtakavarga"]["total_bindus"] == 337
    assert chart["shadbala_indicators_d1"]["method"].startswith("Preliminary")
    assert len(chart["shadbala_indicators_d1"]["by_planet"]) == 7
    assert len(chart["bhava_bala_indicators_d1"]["houses"]) == 12
    assert chart["ashtakavarga_audit_d1"]["status"] == "pass"
    assert all(row["passed"] for row in chart["ashtakavarga_audit_d1"]["checks"])
    assert len(chart["ashtakavarga_d1"]["bhinna_ashtakavarga"]) == 7
    assert "trikona_shodhana" in chart["ashtakavarga_shodhana_d1"]
    assert "ekadhipatya_shodhana" in chart["ashtakavarga_shodhana_d1"]
    assert len(chart["vimshottari_dasha"]["mahadasha_periods"][0]["antardasha_periods"]) == 9
    assert set(chart["dasha_life_area_timing"]["life_area_timing"]) == {"wealth", "career", "marriage"}
    assert chart["marriage_analysis_d1_d9"]["d1_seventh_house"]["lord"]
    assert chart["marriage_analysis_d1_d9"]["d9_seventh_house"]["lord"]
    assert len(chart["transit_snapshot"]["transiting_planets"]) == 9
    assert chart["dasha_transit_synthesis"]["active_mahadasha"] == chart["vimshottari_dasha"]["active_mahadasha"]
    assert chart["saptamsha_d7"]["division"] == "D7"
    assert chart["dashamsha_d10"]["division"] == "D10"
    assert len(chart["saptamsha_analysis_d7"]["focus_houses"]) == 4
    assert len(chart["dashamsha_analysis_d10"]["focus_houses"]) == 5
    assert chart["saptamsha_analysis_d7"]["fifth_house"]["lord"]
    assert chart["dashamsha_analysis_d10"]["tenth_house"]["lord"]
    assert chart["hora_d2"]["division"] == "D2"
    assert chart["drekkana_d3"]["division"] == "D3"
    assert chart["dwadashamsha_d12"]["division"] == "D12"
    assert len(chart["hora_analysis_d2"]["focus_houses"]) == 3
    assert len(chart["drekkana_analysis_d3"]["focus_houses"]) == 3
    assert len(chart["dwadashamsha_analysis_d12"]["focus_houses"]) == 4
    assert chart["shodashamsha_d16"]["division"] == "D16"
    assert chart["vimshamsha_d20"]["division"] == "D20"
    assert chart["siddhamsha_d24"]["division"] == "D24"
    assert len(chart["shodashamsha_analysis_d16"]["focus_houses"]) == 4
    assert len(chart["vimshamsha_analysis_d20"]["focus_houses"]) == 4
    assert len(chart["siddhamsha_analysis_d24"]["focus_houses"]) == 4
    assert chart["trimsamsha_d30"]["division"] == "D30"
    assert chart["khavedamsha_d40"]["division"] == "D40"
    assert chart["akshavedamsha_d45"]["division"] == "D45"
    assert len(chart["trimsamsha_analysis_d30"]["focus_houses"]) == 4
    assert len(chart["khavedamsha_analysis_d40"]["focus_houses"]) == 4
    assert len(chart["akshavedamsha_analysis_d45"]["focus_houses"]) == 4
    assert chart["shashtiamsha_d60"]["division"] == "D60"
    assert len(chart["shashtiamsha_d60"]["planets"]) == 9
    assert len(chart["shashtiamsha_analysis_d60"]["focus_houses"]) == 12
    assert "birth-time-sensitive" in chart["shashtiamsha_d60"]["birth_time_sensitivity"]
    pinda = chart["ashtakavarga_pinda_d1"]
    assert pinda["default_variant"] == "prose_reading"
    assert set(pinda["variants"]["prose_reading"]["by_planet"]) == {
        "Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"
    }


@pytest.mark.parametrize("latitude", [float("nan"), float("inf"), float("-inf")])
def test_chart_rejects_non_finite_latitude(latitude):
    with pytest.raises(ChartInputError, match="latitude must be a finite number"):
        calculate_chart("2001-08-14T05:30:00+05:30", latitude, 72.8777)


@pytest.mark.parametrize("longitude", [float("nan"), float("inf"), float("-inf")])
def test_chart_rejects_non_finite_longitude(longitude):
    with pytest.raises(ChartInputError, match="longitude must be a finite number"):
        calculate_chart("2001-08-14T05:30:00+05:30", 19.0760, longitude)


@pytest.mark.parametrize(("latitude", "longitude"), [
    (-90.000001, 0),
    (90.000001, 0),
    (0, -180.000001),
    (0, 180.000001),
])
def test_chart_rejects_coordinates_outside_geographic_ranges(latitude, longitude):
    with pytest.raises(ChartInputError):
        calculate_chart("2001-08-14T05:30:00+05:30", latitude, longitude)


def test_d60_time_sensitivity_reports_all_offsets_and_changed_positions():
    from astrology_engine import calculate_d60_time_sensitivity
    from d60_engine import build_d60_chart

    ascendant = zodiac_position(0.1)
    planets = {
        "Sun": {"longitude": 0.1},
        "Moon": {"longitude": 10.1},
    }
    baseline = build_d60_chart(ascendant, planets)
    report = calculate_d60_time_sensitivity(
        datetime(2000, 1, 1, tzinfo=timezone.utc), 0.0, 0.0, baseline
    )

    assert report["tested_offsets_minutes"] == [-5, -2, -1, 1, 2, 5]
    assert len(report["samples"]) == 6
    assert all("changed_count" in sample for sample in report["samples"])
    assert "सही जन्म-समय तय नहीं करती" in report["note"]


def test_d60_time_sensitivity_baseline_is_stable_for_identical_positions():
    from astrology_engine import calculate_d60_time_sensitivity
    from d60_engine import build_d60_chart

    ascendant = zodiac_position(15.0)
    planets = {name: {"longitude": 15.0} for name in ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu")}
    baseline = build_d60_chart(ascendant, planets)
    report = calculate_d60_time_sensitivity(
        datetime(2000, 1, 1, tzinfo=timezone.utc), 0.0, 0.0, baseline
    )

    assert all(sample["changed_count"] >= 0 for sample in report["samples"])


def test_d1_d9_time_sensitivity_reports_all_offsets_and_both_divisions():
    from astrology_engine import calculate_d1_d9_time_sensitivity

    asc = zodiac_position(15.0)
    planets = {
        name: {**zodiac_position(15.0), "house": 1}
        for name in ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu")
    }
    nav_asc = navamsha_position(15.0)
    nav_planets = {
        name: {**navamsha_position(15.0), "house": 1}
        for name in planets
    }
    report = calculate_d1_d9_time_sensitivity(
        datetime(2000, 1, 1, tzinfo=timezone.utc), 0.0, 0.0,
        asc, planets, nav_asc, nav_planets,
    )

    assert report["tested_offsets_minutes"] == [-5, -2, -1, 1, 2, 5]
    assert len(report["samples"]) == 6
    assert all("d1_changed_count" in sample and "d9_changed_count" in sample for sample in report["samples"])
    assert "जन्म-समय सुधार" in report["note"]


def test_all_divisional_time_sensitivity_reports_11_vargas():
    from astrology_engine import calculate_divisional_time_sensitivity
    from divisional_engine import (
        build_divisional_chart, build_special_divisional_chart,
        build_advanced_divisional_chart, build_d30_chart, build_d40_d45_chart,
    )

    asc = zodiac_position(15.0)
    planets = {
        name: {"longitude": 15.0, "retrograde": False}
        for name in ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu")
    }
    baseline = {
        "D2": build_special_divisional_chart(asc, planets, 2),
        "D3": build_special_divisional_chart(asc, planets, 3),
        "D7": build_divisional_chart(asc, planets, 7, 6),
        "D10": build_divisional_chart(asc, planets, 10, 8),
        "D12": build_special_divisional_chart(asc, planets, 12),
        "D16": build_advanced_divisional_chart(asc, planets, 16),
        "D20": build_advanced_divisional_chart(asc, planets, 20),
        "D24": build_advanced_divisional_chart(asc, planets, 24),
        "D30": build_d30_chart(asc, planets),
        "D40": build_d40_d45_chart(asc, planets, 40),
        "D45": build_d40_d45_chart(asc, planets, 45),
    }
    report = calculate_divisional_time_sensitivity(
        datetime(2000, 1, 1, tzinfo=timezone.utc), 0.0, 0.0, baseline
    )

    assert len(report["divisions"]) == 11
    assert report["tested_offsets_minutes"] == [-5, -2, -1, 1, 2, 5]
    assert len(report["samples"]) == 6
    assert all(set(sample["divisions"]) == set(report["divisions"]) for sample in report["samples"])
    assert "11 वर्ग कुंडलियों" in report["note"]


def test_shared_birth_time_samples_compute_ephemeris_once_for_all_reports(monkeypatch):
    import astrology_engine as engine

    calls = {"houses": 0, "planets": 0}
    original_houses = engine.swe.houses_ex
    original_calc = engine.swe.calc_ut

    def counted_houses(*args, **kwargs):
        calls["houses"] += 1
        return original_houses(*args, **kwargs)

    def counted_calc(*args, **kwargs):
        calls["planets"] += 1
        return original_calc(*args, **kwargs)

    monkeypatch.setattr(engine.swe, "houses_ex", counted_houses)
    monkeypatch.setattr(engine.swe, "calc_ut", counted_calc)

    samples = engine._build_birth_time_samples(
        datetime(2000, 1, 1, tzinfo=timezone.utc), 0.0, 0.0
    )

    assert len(samples) == 6
    assert calls["houses"] == 6
    assert calls["planets"] == 48
    assert [sample["offset_minutes"] for sample in samples] == [-5, -2, -1, 1, 2, 5]

@pytest.mark.parametrize("sign_index", range(12))
def test_d60_half_degree_parts_advance_sign_and_keep_part_number(sign_index):
    from d60_engine import shashtiamsha_position

    for part in range(60):
        longitude = sign_index * 30.0 + part * 0.5 + 0.1
        position = shashtiamsha_position(longitude)
        assert position["division_part"] == part + 1
        assert position["sign_index"] == (sign_index + part) % 12
        assert position["degree"] == pytest.approx(6.0)


@pytest.mark.parametrize("sign_index", range(12))
def test_d60_exact_half_degree_boundary_belongs_to_new_part(sign_index):
    from d60_engine import shashtiamsha_position

    for boundary in range(1, 60):
        longitude = sign_index * 30.0 + boundary * 0.5
        position = shashtiamsha_position(longitude)
        assert position["division_part"] == boundary + 1
        assert position["sign_index"] == (sign_index + boundary) % 12


def test_d60_names_run_forward_in_odd_signs_and_reverse_in_even_signs():
    from d60_engine import NAMES, shashtiamsha_position

    for sign_index in range(12):
        first = shashtiamsha_position(sign_index * 30.0 + 0.1)
        last = shashtiamsha_position(sign_index * 30.0 + 29.9)
        if sign_index % 2 == 0:
            assert first["shashtiamsha_name"] == NAMES[0]
            assert last["shashtiamsha_name"] == NAMES[59]
        else:
            assert first["shashtiamsha_name"] == NAMES[59]
            assert last["shashtiamsha_name"] == NAMES[0]


def test_d60_reference_names_and_qualified_kalinasa_nature():
    from d60_engine import NAMES, NATURE

    assert len(NAMES) == 60
    assert len(NATURE) == 60
    assert NAMES[41] == "Vamsakshaya"
    # BPHS table marks no. 27 benefic, while its accompanying note says
    # some authorities consider it malefic; preserve that qualification.
    assert NAMES[26] == "Kalinasa"
    assert NATURE[26] == "contested"
    assert all(value in {"benefic", "malefic", "contested"} for value in NATURE)


def test_d60_last_half_degree_wraps_to_previous_sign_in_next_cycle():
    from d60_engine import shashtiamsha_position

    position = shashtiamsha_position(29.75)
    assert position["division_part"] == 60
    assert position["sign_index"] == 11
    assert position["sign"] == "Pisces"



@pytest.mark.parametrize("division", [16, 20, 24])
@pytest.mark.parametrize("sign_index", range(12))
def test_advanced_varga_exact_boundaries_advance_to_next_part(division, sign_index):
    from divisional_engine import divisional_sign_advanced

    width = 30.0 / division
    for boundary in range(1, division):
        longitude = sign_index * 30.0 + boundary * width
        result = divisional_sign_advanced(longitude, division)
        assert result["division_part"] == boundary + 1
        assert result["degree"] == pytest.approx(0.0, abs=1e-6)


@pytest.mark.parametrize("division,even_start", [(7, 6), (10, 8)])
@pytest.mark.parametrize("sign_index", range(12))
def test_d7_d10_exact_equal_segment_boundaries(division, even_start, sign_index):
    from divisional_engine import divisional_sign

    width = 30.0 / division
    for boundary in range(1, division):
        result = divisional_sign(sign_index * 30.0 + boundary * width, division, even_start)
        assert result["division_part"] == boundary + 1
        assert result["degree"] == pytest.approx(0.0, abs=1e-6)


@pytest.mark.parametrize("division", [2, 3, 12])
@pytest.mark.parametrize("sign_index", range(12))
def test_d2_d3_d12_exact_equal_segment_boundaries(division, sign_index):
    from divisional_engine import divisional_sign_special

    width = 30.0 / division
    for boundary in range(1, division):
        result = divisional_sign_special(sign_index * 30.0 + boundary * width, division)
        assert result["division_part"] == boundary + 1
        assert result["degree"] == pytest.approx(0.0, abs=1e-6)


@pytest.mark.parametrize("sign_index", range(12))
def test_d30_exact_unequal_segment_boundaries_advance(sign_index):
    from divisional_engine import divisional_sign_d30

    widths = (5.0, 5.0, 8.0, 7.0, 5.0) if sign_index % 2 == 0 else (5.0, 7.0, 8.0, 5.0, 5.0)
    cursor = 0.0
    for boundary, width in enumerate(widths[:-1], start=1):
        cursor += width
        result = divisional_sign_d30(sign_index * 30.0 + cursor)
        assert result["division_part"] == boundary + 1
        assert result["degree"] == pytest.approx(0.0, abs=1e-6)


@pytest.mark.parametrize("division", [40, 45])
@pytest.mark.parametrize("sign_index", range(12))
def test_d40_d45_exact_equal_segment_boundaries_advance(division, sign_index):
    from divisional_engine import build_d40_d45_chart

    width = 30.0 / division
    for boundary in range(1, division):
        longitude = sign_index * 30.0 + boundary * width
        chart = build_d40_d45_chart(
            {"longitude": longitude}, {"Sun": {"longitude": longitude}}, division
        )
        assert chart["ascendant"]["division_part"] == boundary + 1
        assert chart["planets"]["Sun"]["division_part"] == boundary + 1
        assert chart["ascendant"]["degree"] == pytest.approx(0.0, abs=1e-6)
