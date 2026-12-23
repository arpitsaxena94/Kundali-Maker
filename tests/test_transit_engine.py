from datetime import datetime, timezone

from transit_engine import calculate_transit_snapshot


def test_transit_snapshot_is_sidereal_and_returns_nine_grahas():
    natal = {
        "Sun":{"longitude":100.0,"sign_index":3,"house":1},
        "Moon":{"longitude":120.0,"sign_index":4,"house":2},
    }
    result = calculate_transit_snapshot(
        {"sign_index":0}, natal, datetime(2026,12,24,tzinfo=timezone.utc)
    )
    assert result["ayanamsha"] == "Lahiri"
    assert len(result["transiting_planets"]) == 9
    assert result["transiting_planets"]["Ketu"]["sign_index"] == (
        result["transiting_planets"]["Rahu"]["sign_index"] + 6
    ) % 12
    assert all(1 <= p["house_from_lagna"] <= 12
               for p in result["transiting_planets"].values())


def test_transit_rejects_naive_datetime():
    import pytest
    with pytest.raises(ValueError):
        calculate_transit_snapshot({"sign_index":0},{},datetime(2026,1,1))
