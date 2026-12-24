from datetime import datetime

import pytest

from timezone_utils import (
    AmbiguousLocalTimeError,
    NonexistentLocalTimeError,
    local_utc_offset,
)


def test_india_offset_is_ist():
    assert local_utc_offset(datetime(1994, 6, 1, 5, 30), "Asia/Kolkata") == "+05:30"


def test_historical_new_york_winter_offset():
    assert local_utc_offset(datetime(2001, 1, 15, 12, 0), "America/New_York") == "-05:00"


def test_historical_new_york_summer_offset():
    assert local_utc_offset(datetime(2001, 7, 15, 12, 0), "America/New_York") == "-04:00"


def test_rejects_nonexistent_time_during_spring_forward():
    with pytest.raises(NonexistentLocalTimeError, match="does not exist"):
        local_utc_offset(datetime(2024, 3, 10, 2, 30), "America/New_York")


def test_rejects_ambiguous_time_during_fall_back():
    with pytest.raises(AmbiguousLocalTimeError, match="occurred twice"):
        local_utc_offset(datetime(2024, 11, 3, 1, 30), "America/New_York")


def test_rejects_aware_datetime_input():
    with pytest.raises(ValueError, match="must not include"):
        local_utc_offset(datetime.fromisoformat("2024-01-01T12:00:00+05:30"), "Asia/Kolkata")
