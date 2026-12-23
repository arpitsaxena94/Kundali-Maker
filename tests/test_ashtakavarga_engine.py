import pytest

from ashtakavarga_engine import calculate_ashtakavarga, EXPECTED_TOTALS


@pytest.fixture
def sample_signs():
    return {
        "Sun": 0, "Moon": 1, "Mars": 2, "Mercury": 3,
        "Jupiter": 4, "Venus": 5, "Saturn": 6,
        "Rahu": 7, "Ketu": 1,
    }


def test_all_bhinna_tables_have_classical_fixed_totals(sample_signs):
    result = calculate_ashtakavarga(sample_signs, 0)
    tables = result["bhinna_ashtakavarga"]
    assert {p: tables[p]["total_bindus"] for p in EXPECTED_TOTALS} == EXPECTED_TOTALS
    assert result["sarvashtakavarga"]["total_bindus"] == 337


def test_sarvashtakavarga_is_sum_of_seven_bhinna_tables(sample_signs):
    result = calculate_ashtakavarga(sample_signs, 4)
    for sign_index, sav_row in enumerate(result["sarvashtakavarga"]["by_sign"]):
        expected = sum(
            result["bhinna_ashtakavarga"][planet]["by_sign"][sign_index]["bindus"]
            for planet in EXPECTED_TOTALS
        )
        assert sav_row["bindus"] == expected


def test_house_view_rotates_sign_tables_from_ascendant(sample_signs):
    result = calculate_ashtakavarga(sample_signs, 3)
    sun = result["bhinna_ashtakavarga"]["Sun"]
    assert sun["by_house"][0]["sign"] == "Cancer"
    assert sun["by_house"][0]["bindus"] == sun["by_sign"][3]["bindus"]
    assert result["sarvashtakavarga"]["by_house"][0]["sign"] == "Cancer"


def test_rahu_ketu_do_not_change_classical_bav(sample_signs):
    first = calculate_ashtakavarga(sample_signs, 2)
    sample_signs["Rahu"] = 11
    sample_signs["Ketu"] = 5
    second = calculate_ashtakavarga(sample_signs, 2)
    assert first == second


def test_invalid_missing_classical_contributor_fails_clearly():
    with pytest.raises(KeyError):
        calculate_ashtakavarga({"Sun": 0}, 0)
