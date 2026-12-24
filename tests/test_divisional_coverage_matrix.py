"""Broad boundary and interpretation-coverage matrix for D2-D60 vargas.

These are deterministic rule/regression tests for the implemented mapping
conventions, not independent proof that every lineage-specific convention is
universally accepted.
"""
import pytest

from divisional_engine import (
    divisional_sign, divisional_sign_special, divisional_sign_advanced,
    divisional_sign_d30, build_divisional_chart, build_special_divisional_chart,
    build_advanced_divisional_chart, build_d30_chart, build_d40_d45_chart,
    analyze_d2, analyze_d3, analyze_d7, analyze_d10, analyze_d12,
    analyze_d16, analyze_d20, analyze_d24, analyze_d30, analyze_d40, analyze_d45,
)
from d60_engine import build_d60_chart, analyze_d60


PLANETS = {
    name: {"longitude": (i * 37.0 + 13.25) % 360.0, "retrograde": False}
    for i, name in enumerate(
        ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu")
    )
}


@pytest.mark.parametrize("division,fn,args", [
    (7, divisional_sign, (7, 6)),
    (10, divisional_sign, (10, 8)),
    (2, divisional_sign_special, (2,)),
    (3, divisional_sign_special, (3,)),
    (12, divisional_sign_special, (12,)),
    (16, divisional_sign_advanced, (16,)),
    (20, divisional_sign_advanced, (20,)),
    (24, divisional_sign_advanced, (24,)),
])
@pytest.mark.parametrize("rashi", range(12))
def test_equal_varga_all_internal_boundaries_advance_one_part(division, fn, args, rashi):
    width = 30.0 / division
    for boundary_no in range(1, division):
        boundary = rashi * 30.0 + boundary_no * width
        before = fn(boundary - 1e-8, *args)
        after = fn(boundary, *args)
        assert before["division_part"] == boundary_no
        assert after["division_part"] == boundary_no + 1
        assert after["degree"] == pytest.approx(0.0, abs=1e-5)
        assert before["degree"] == pytest.approx(30.0, abs=1e-4)


@pytest.mark.parametrize("division,fn,args", [
    (7, divisional_sign, (7, 6)),
    (10, divisional_sign, (10, 8)),
    (2, divisional_sign_special, (2,)),
    (3, divisional_sign_special, (3,)),
    (12, divisional_sign_special, (12,)),
    (16, divisional_sign_advanced, (16,)),
    (20, divisional_sign_advanced, (20,)),
    (24, divisional_sign_advanced, (24,)),
])
@pytest.mark.parametrize("rashi", range(12))
def test_equal_varga_segment_start_and_end_are_in_range(division, fn, args, rashi):
    width = 30.0 / division
    for part in range(division):
        start = rashi * 30.0 + part * width
        end = rashi * 30.0 + (part + 1) * width
        first = fn(start, *args)
        last = fn(end - 1e-8, *args)
        assert first["division_part"] == part + 1
        assert last["division_part"] == part + 1
        assert 0.0 <= first["degree"] < 1e-4
        assert 29.999 <= last["degree"] <= 30.0


@pytest.mark.parametrize("rashi", range(12))
def test_d30_all_five_unequal_boundaries_and_destination_signs(rashi):
    fn = divisional_sign_d30
    widths = (5.0, 5.0, 8.0, 7.0, 5.0) if rashi % 2 == 0 else (5.0, 7.0, 8.0, 5.0, 5.0)
    cursor = 0.0
    for index, width in enumerate(widths, start=1):
        start = rashi * 30.0 + cursor
        result = fn(start)
        assert result["division_part"] == index
        assert result["degree"] == pytest.approx(0.0)
        assert result["part_width_degrees"] == width
        cursor += width
        if index < 5:
            before = fn(rashi * 30.0 + cursor - 1e-8)
            after = fn(rashi * 30.0 + cursor)
            assert before["division_part"] == index
            assert after["division_part"] == index + 1
            assert before["degree"] == pytest.approx(30.0, abs=1e-4)
            assert after["degree"] == pytest.approx(0.0)


@pytest.mark.parametrize("division", [40, 45])
@pytest.mark.parametrize("rashi", range(12))
def test_d40_d45_all_internal_boundaries(division, rashi):
    width = 30.0 / division
    for part in range(1, division):
        boundary = rashi * 30.0 + part * width
        before_chart = build_d40_d45_chart({"longitude": boundary - 1e-8}, {}, division)
        after_chart = build_d40_d45_chart({"longitude": boundary}, {}, division)
        before = before_chart["ascendant"]
        after = after_chart["ascendant"]
        assert before["division_part"] == part
        assert after["division_part"] == part + 1
        assert before["degree"] == pytest.approx(30.0, abs=1e-4)
        assert after["degree"] == pytest.approx(0.0, abs=1e-5)


def _chart_for(division):
    asc = {"longitude": 123.456}
    if division in (7, 10):
        return build_divisional_chart(asc, PLANETS, division, 6 if division == 7 else 8)
    if division in (2, 3, 12):
        return build_special_divisional_chart(asc, PLANETS, division)
    if division in (16, 20, 24):
        return build_advanced_divisional_chart(asc, PLANETS, division)
    if division == 30:
        return build_d30_chart(asc, PLANETS)
    if division in (40, 45):
        return build_d40_d45_chart(asc, PLANETS, division)
    if division == 60:
        return build_d60_chart(asc, PLANETS)
    raise AssertionError(division)


@pytest.mark.parametrize("division,analyzer", [
    (2, analyze_d2), (3, analyze_d3), (7, analyze_d7), (10, analyze_d10),
    (12, analyze_d12), (16, analyze_d16), (20, analyze_d20), (24, analyze_d24),
    (30, analyze_d30), (40, analyze_d40), (45, analyze_d45), (60, analyze_d60),
])
def test_each_supported_varga_has_a_populated_interpretation_layer(division, analyzer):
    result = analyzer(_chart_for(division))
    assert result.get("focus_houses")
    assert all(1 <= row["house"] <= 12 for row in result["focus_houses"])
    assert result.get("note")
    assert all(row.get("lord") for row in result["focus_houses"])
