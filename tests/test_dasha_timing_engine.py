from datetime import datetime, timezone

import pytest

from dasha_timing_engine import build_dasha_life_area_timing


def _dasha(start="2025-01-01T00:00:00+00:00", end="2026-01-01T00:00:00+00:00"):
    return {"mahadasha_periods": [{
        "lord":"Mercury", "start_date":start, "end_date":end,
        "antardasha_periods":[{"lord":"Venus", "start_date":start, "end_date":end}]
    }]}


def test_dasha_periods_are_mapped_to_life_area_house_links():
    result = build_dasha_life_area_timing(
        _dasha(), {"bhavesh":[
            {"lord":"Mercury","owns_houses":[2,5]},
            {"lord":"Venus","owns_houses":[1,6]},
        ]}, {"Mercury":{"house":10}, "Venus":{"house":7}},
        as_of=datetime(2025,6,1,tzinfo=timezone.utc)
    )
    for area in ("wealth", "career", "marriage"):
        current = result["life_area_timing"][area]["current_periods"]
        assert len(current) == 1
        assert current[0]["active"] is True
        assert current[0]["has_house_connection"] is True


def test_unrelated_dasha_lords_are_not_marked_as_house_connected():
    dasha = {"mahadasha_periods":[{
        "lord":"Sun","start_date":"2025-01-01T00:00:00+00:00",
        "end_date":"2026-01-01T00:00:00+00:00",
        "antardasha_periods":[{
            "lord":"Moon","start_date":"2025-01-01T00:00:00+00:00",
            "end_date":"2026-01-01T00:00:00+00:00"
        }]
    }]}
    result = build_dasha_life_area_timing(
        dasha, {"bhavesh":[]}, {"Sun":{"house":3},"Moon":{"house":4}},
        as_of=datetime(2025,6,1,tzinfo=timezone.utc)
    )
    for area in result["life_area_timing"].values():
        assert result["life_area_timing"][area["title"]]["current_periods"][0]["has_house_connection"] is False


@pytest.mark.parametrize(
    "instant, expected",
    [
        ("2024-12-31T18:30:00+00:00", False),
        ("2025-01-01T00:00:00+00:00", True),
        ("2025-06-01T00:00:00+00:00", True),
        ("2026-01-01T00:00:00+00:00", False),
    ],
)
def test_dasha_active_window_is_start_inclusive_end_exclusive(instant, expected):
    result = build_dasha_life_area_timing(
        _dasha(), {"bhavesh":[]}, {},
        as_of=datetime.fromisoformat(instant)
    )
    assert result["life_area_timing"]["wealth"]["periods"][0]["active"] is expected


def test_timezone_offsets_are_normalized_before_active_period_comparison():
    result = build_dasha_life_area_timing(
        _dasha(), {"bhavesh":[]}, {},
        as_of=datetime.fromisoformat("2025-01-01T05:30:00+05:30")
    )
    assert result["as_of_utc"] == "2025-01-01T00:00:00+00:00"
    assert result["life_area_timing"]["wealth"]["periods"][0]["active"] is True


def test_naive_as_of_datetime_is_rejected():
    with pytest.raises(ValueError, match="as_of must include a UTC offset"):
        build_dasha_life_area_timing(
            _dasha(), {"bhavesh":[]}, {},
            as_of=datetime(2025, 6, 1)
        )


@pytest.mark.parametrize("start,end", [
    ("2025-01-01T00:00:00", "2026-01-01T00:00:00+00:00"),
    ("2025-01-01T00:00:00+00:00", "2026-01-01T00:00:00"),
])
def test_naive_period_boundaries_are_rejected(start, end):
    with pytest.raises(ValueError, match="must include a UTC offset"):
        build_dasha_life_area_timing(
            _dasha(start, end), {"bhavesh":[]}, {},
            as_of=datetime(2025, 6, 1, tzinfo=timezone.utc)
        )


def test_non_positive_antardasha_interval_is_rejected():
    with pytest.raises(ValueError, match="end_date must be after start_date"):
        build_dasha_life_area_timing(
            _dasha("2026-01-01T00:00:00+00:00", "2025-01-01T00:00:00+00:00"),
            {"bhavesh":[]}, {},
            as_of=datetime(2025, 6, 1, tzinfo=timezone.utc)
        )
