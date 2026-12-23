from ashtakavarga_engine import (
    _trikona_shodhana, _ekadhipatya_shodhana,
    calculate_ashtakavarga, calculate_shodhana,
)


def test_trikona_shodhana_subtracts_common_minimum():
    values = [2] + [0]*3 + [5] + [0]*3 + [8] + [0]*3
    result = _trikona_shodhana(values)
    assert [result[i] for i in (0,4,8)] == [0,3,6]


def test_trikona_shodhana_skips_trine_containing_zero():
    values = [0] + [0]*3 + [4] + [0]*3 + [7] + [0]*3
    assert _trikona_shodhana(values) == values


def test_equal_nonzero_trine_reduces_to_zero():
    values = [3] + [0]*3 + [3] + [0]*3 + [3] + [0]*3
    result = _trikona_shodhana(values)
    assert [result[i] for i in (0,4,8)] == [0,0,0]


def test_ekadhipatya_empty_pair_reduces_both_to_smaller():
    values = [5] + [0]*6 + [2] + [0]*4
    result = _ekadhipatya_shodhana(values, set())
    assert (result[0], result[7]) == (2,2)


def test_ekadhipatya_equal_unoccupied_pair_reduces_to_zero():
    values = [3] + [0]*6 + [3] + [0]*4
    result = _ekadhipatya_shodhana(values, set())
    assert (result[0], result[7]) == (0,0)


def test_ekadhipatya_occupied_pair_keeps_both():
    values = [5] + [0]*6 + [2] + [0]*4
    result = _ekadhipatya_shodhana(values, {0,7})
    assert (result[0], result[7]) == (5,2)


def test_ekadhipatya_reduces_unoccupied_sign_against_occupied():
    values = [2] + [0]*6 + [5] + [0]*4
    result = _ekadhipatya_shodhana(values, {0})
    assert (result[0], result[7]) == (2,3)


def test_full_shodhana_preserves_original_and_returns_all_seven_tables():
    signs = {"Sun":0,"Moon":1,"Mars":2,"Mercury":3,"Jupiter":4,
             "Venus":5,"Saturn":6,"Rahu":7,"Ketu":1}
    raw = calculate_ashtakavarga(signs, 3)
    reduced = calculate_shodhana(raw, signs)
    assert raw["sarvashtakavarga"]["total_bindus"] == 337
    assert set(reduced["trikona_shodhana"]["bhinna_ashtakavarga"]) == {
        "Sun","Moon","Mars","Mercury","Jupiter","Venus","Saturn"
    }
    for stage in ("trikona_shodhana","ekadhipatya_shodhana"):
        sav = reduced[stage]["sarvashtakavarga"]
        assert len(sav["by_house"]) == 12
        assert all(row["bindus"] >= 0 for row in sav["by_sign"])
