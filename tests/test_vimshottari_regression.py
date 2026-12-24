"""Regression tests for Vimshottari birth balance and period boundaries."""
from datetime import datetime, timedelta, timezone

import pytest

from astrology_engine import (
    DAYS_PER_VIMSHOTTARI_YEAR,
    NAKSHATRAS,
    NAKSHATRA_SPAN,
    VIMSHOTTARI_LORDS,
    VIMSHOTTARI_YEARS,
    calculate_vimshottari_dasha,
    nakshatra_position,
)


BIRTH = datetime(2000, 1, 1, 12, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize(("nak_index", "expected_lord"), [
    (0, "Ketu"), (1, "Venus"), (2, "Sun"), (3, "Moon"),
    (4, "Mars"), (5, "Rahu"), (6, "Jupiter"), (7, "Saturn"),
    (8, "Mercury"), (9, "Ketu"), (26, "Mercury"),
])
def test_nakshatra_lord_sequence(nak_index, expected_lord):
    position = nakshatra_position(nak_index * NAKSHATRA_SPAN)
    assert position["name"] == NAKSHATRAS[nak_index]
    assert position["lord"] == expected_lord


def test_nakshatra_boundary_enters_next_nakshatra_and_pada():
    boundary = NAKSHATRA_SPAN
    before = nakshatra_position(boundary - 1e-8)
    at = nakshatra_position(boundary)
    assert before["number"] == 1
    assert at["number"] == 2
    assert at["pada"] == 1
    assert at["lord"] == "Venus"


@pytest.mark.parametrize("longitude", [-720.0, -360.0, 0.0, 360.0, 720.0])
def test_nakshatra_longitude_wraparound(longitude):
    assert nakshatra_position(longitude) == nakshatra_position(0.0)


@pytest.mark.parametrize(("nak_index", "fraction"), [
    (0, 0.0), (0, 0.25), (4, 0.5), (17, 0.875), (26, 0.999),
])
def test_birth_balance_is_proportional_to_moon_progress(nak_index, fraction):
    longitude = (nak_index + fraction) * NAKSHATRA_SPAN
    result = calculate_vimshottari_dasha(longitude, BIRTH)
    lord_index = nak_index % 9
    total_days = VIMSHOTTARI_YEARS[lord_index] * DAYS_PER_VIMSHOTTARI_YEAR

    assert result["birth_nakshatra"] == NAKSHATRAS[nak_index]
    assert result["birth_nakshatra_lord"] == VIMSHOTTARI_LORDS[lord_index]
    assert result["balance_at_birth"]["elapsed_days"] == pytest.approx(total_days * fraction, abs=0.002)
    assert result["balance_at_birth"]["remaining_days"] == pytest.approx(total_days * (1 - fraction), abs=0.002)
    assert result["balance_at_birth"]["elapsed_days"] + result["balance_at_birth"]["remaining_days"] == pytest.approx(total_days, abs=0.002)


def test_first_mahadasha_contains_birth_and_ends_at_birth_plus_balance():
    result = calculate_vimshottari_dasha(5.0, BIRTH)
    first = result["mahadasha_periods"][0]
    start = datetime.fromisoformat(first["start_date"])
    end = datetime.fromisoformat(first["end_date"])
    birth = BIRTH

    assert start < birth < end
    assert end == datetime.fromisoformat(result["balance_at_birth"]["ends_at"])
    assert first["remaining_at_birth_days"] == result["balance_at_birth"]["remaining_days"]


def test_nine_mahadashas_follow_sequence_and_cover_120_years():
    result = calculate_vimshottari_dasha(42.0, BIRTH)
    periods = result["mahadasha_periods"]

    assert len(periods) == 9
    assert [p["lord"] for p in periods] == [
        VIMSHOTTARI_LORDS[(3 + i) % 9] for i in range(9)
    ]
    assert sum(p["duration_years"] for p in periods) == 120


@pytest.mark.parametrize("longitude", [0.0, 13.3333333333, 123.456, 359.999999])
def test_mahadasha_and_antardasha_periods_are_contiguous(longitude):
    result = calculate_vimshottari_dasha(longitude, BIRTH)
    periods = result["mahadasha_periods"]

    for previous, current in zip(periods, periods[1:]):
        assert previous["end_date"] == current["start_date"]

    for maha in periods:
        antar = maha["antardasha_periods"]
        assert len(antar) == 9
        assert antar[0]["start_date"] == maha["start_date"]
        assert antar[-1]["end_date"] == maha["end_date"]
        for previous, current in zip(antar, antar[1:]):
            assert previous["end_date"] == current["start_date"]
        assert sum(p["duration_years"] for p in antar) == pytest.approx(
            maha["duration_years"], abs=1e-7
        )


def test_antardasha_order_begins_with_mahadasha_lord():
    result = calculate_vimshottari_dasha(88.0, BIRTH)
    for maha in result["mahadasha_periods"]:
        expected = [
            VIMSHOTTARI_LORDS[(VIMSHOTTARI_LORDS.index(maha["lord"]) + i) % 9]
            for i in range(9)
        ]
        assert [p["lord"] for p in maha["antardasha_periods"]] == expected


def test_birth_datetime_timezone_representation_does_not_change_periods():
    utc_result = calculate_vimshottari_dasha(151.25, BIRTH)
    local_result = calculate_vimshottari_dasha(
        151.25,
        datetime(2000, 1, 1, 17, 30, tzinfo=timezone(timedelta(hours=5, minutes=30))),
    )
    assert utc_result["mahadasha_periods"] == local_result["mahadasha_periods"]
    assert utc_result["balance_at_birth"] == local_result["balance_at_birth"]


def test_dasha_rejects_naive_birth_datetime():
    with pytest.raises(ValueError):
        calculate_vimshottari_dasha(12.0, datetime(2000, 1, 1))
