from pinda_engine import calculate_pinda


def _sample_shodhana():
    return {"ekadhipatya_shodhana":{"bhinna_ashtakavarga":{
        planet:{"by_sign":[{"sign_index":i,"sign":"x","bindus":(1 if i==0 else 2 if i==1 else 0)}
                           for i in range(12)]}
        for planet in ("Sun","Moon","Mars","Mercury","Jupiter","Venus","Saturn")
    }}}


def test_pinda_returns_rashi_graha_and_shodhya_components_for_all_seven():
    signs={"Sun":0,"Moon":1,"Mars":2,"Mercury":3,"Jupiter":4,"Venus":5,"Saturn":6}
    result=calculate_pinda(_sample_shodhana(),signs)
    prose=result["variants"]["prose_reading"]["by_planet"]["Sun"]
    assert prose["rashi_pinda"] == 27
    assert prose["graha_pinda"] == 18
    assert prose["shodhya_pinda"] == 45
    assert set(result["variants"]["prose_reading"]["by_planet"]) == {
        "Sun","Moon","Mars","Mercury","Jupiter","Venus","Saturn"
    }


def test_pinda_exposes_alternate_parenthetical_multiplier_reading():
    signs={"Sun":0,"Moon":1,"Mars":2,"Mercury":3,"Jupiter":4,"Venus":5,"Saturn":6}
    result=calculate_pinda(_sample_shodhana(),signs)
    assert result["default_variant"] == "prose_reading"
    prose=result["variants"]["prose_reading"]["by_planet"]["Sun"]
    alternate=result["variants"]["parenthetical_table_reading"]["by_planet"]["Sun"]
    assert prose["shodhya_pinda"] != alternate["shodhya_pinda"]


def test_pinda_requires_ekadhipatya_shodhana_tables():
    import pytest
    with pytest.raises(ValueError):
        calculate_pinda({}, {})
