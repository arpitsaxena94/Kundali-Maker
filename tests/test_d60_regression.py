"""Regression coverage for all Parashari D60 half-degree boundaries."""
import pytest

from d60_engine import NAMES, SIGNS, shashtiamsha_position


@pytest.mark.parametrize("rashi_index", range(12))
@pytest.mark.parametrize("part_index", range(1, 60))
def test_every_d60_half_degree_boundary_advances_part_and_sign(rashi_index, part_index):
    boundary = rashi_index * 30.0 + part_index * 0.5
    before = shashtiamsha_position(boundary - 1e-8)
    after = shashtiamsha_position(boundary)

    assert before["division_part"] == part_index
    assert after["division_part"] == part_index + 1
    assert after["sign_index"] == (before["sign_index"] + 1) % 12
    assert after["shashtiamsha_number"] == (
        before["shashtiamsha_number"] + (1 if rashi_index % 2 == 0 else -1)
    )


@pytest.mark.parametrize("longitude", [-720.0, -360.0, 0.0, 360.0, 720.0])
def test_d60_wraps_equivalent_longitudes(longitude):
    assert shashtiamsha_position(longitude) == shashtiamsha_position(0.0)


@pytest.mark.parametrize("rashi_index", range(12))
def test_d60_last_part_stays_inside_natal_sign_segment(rashi_index):
    longitude = rashi_index * 30.0 + 29.999999
    result = shashtiamsha_position(longitude)

    assert result["division_part"] == 60
    assert result["sign_index"] == (rashi_index + 59) % 12
    assert result["sign"] == SIGNS[result["sign_index"]]
    assert result["segment_end_degree"] == 30.0


@pytest.mark.parametrize("rashi_index", range(12))
def test_d60_amsha_name_index_runs_forward_in_odd_signs_and_reverse_in_even_signs(rashi_index):
    for part_index in (0, 1, 29, 30, 58, 59):
        longitude = rashi_index * 30.0 + part_index * 0.5
        result = shashtiamsha_position(longitude)
        expected_index = part_index if rashi_index % 2 == 0 else 59 - part_index

        assert result["shashtiamsha_number"] == expected_index + 1
        assert result["shashtiamsha_name"] == NAMES[expected_index]
