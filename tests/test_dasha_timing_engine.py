from datetime import datetime, timezone

from dasha_timing_engine import build_dasha_life_area_timing


def test_dasha_periods_are_mapped_to_life_area_house_links():
    start = "2025-01-01T00:00:00+00:00"
    end = "2026-01-01T00:00:00+00:00"
    dasha = {"mahadasha_periods": [{
        "lord":"Mercury", "start_date":start, "end_date":end,
        "antardasha_periods":[{
            "lord":"Venus", "start_date":start, "end_date":end
        }]
    }]}
    planets = {
        "Mercury":{"house":10},
        "Venus":{"house":7},
    }
    bhavesh = {"bhavesh":[
        {"lord":"Mercury","owns_houses":[2,5]},
        {"lord":"Venus","owns_houses":[1,6]},
    ]}
    result = build_dasha_life_area_timing(
        dasha, bhavesh, planets,
        as_of=datetime(2025,6,1,tzinfo=timezone.utc)
    )
    wealth = result["life_area_timing"]["wealth"]["current_periods"]
    career = result["life_area_timing"]["career"]["current_periods"]
    marriage = result["life_area_timing"]["marriage"]["current_periods"]
    assert len(wealth) == 1
    assert wealth[0]["active"] is True
    assert wealth[0]["has_house_connection"] is True
    assert len(career) == 1
    assert career[0]["has_house_connection"] is True
    assert len(marriage) == 1
    assert marriage[0]["has_house_connection"] is True


def test_unrelated_dasha_lords_are_not_marked_as_house_connected():
    start = "2025-01-01T00:00:00+00:00"
    end = "2026-01-01T00:00:00+00:00"
    dasha = {"mahadasha_periods":[{
        "lord":"Sun","start_date":start,"end_date":end,
        "antardasha_periods":[{"lord":"Moon","start_date":start,"end_date":end}]
    }]}
    result = build_dasha_life_area_timing(
        dasha, {"bhavesh":[]}, {"Sun":{"house":3},"Moon":{"house":4}},
        as_of=datetime(2025,6,1,tzinfo=timezone.utc)
    )
    for area in result["life_area_timing"].values():
        assert area["current_periods"][0]["has_house_connection"] is False
