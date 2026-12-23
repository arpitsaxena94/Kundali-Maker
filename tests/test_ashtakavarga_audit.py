from ashtakavarga_engine import calculate_ashtakavarga, calculate_shodhana
from pinda_engine import calculate_pinda
from ashtakavarga_audit import audit_ashtakavarga


def test_ashtakavarga_audit_checks_totals_nonnegative_and_pinda():
    signs = {"Sun": 0, "Moon": 1, "Mars": 2, "Mercury": 3,
             "Jupiter": 4, "Venus": 5, "Saturn": 6, "Rahu": 7, "Ketu": 1}
    raw = calculate_ashtakavarga(signs, 0)
    shodhana = calculate_shodhana(raw, signs)
    pinda = calculate_pinda(shodhana, signs)
    result = audit_ashtakavarga(raw, shodhana, pinda)
    assert result["status"] == "pass"
    assert all(item["passed"] for item in result["checks"])
    assert any("occupancy convention" in item for item in result["caveats"])
