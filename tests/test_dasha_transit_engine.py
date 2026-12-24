from dasha_transit_engine import synthesize_dasha_transits


def _periods(md="Venus", ad="Saturn"):
    return {"active_mahadasha":md,"active_antardasha":ad,
            "mahadasha_periods":[{"lord":md,"antardasha_periods":[{"lord":ad}]}]}


def _transits(houses):
    names=("Sun","Moon","Mars","Mercury","Jupiter","Venus","Saturn","Rahu","Ketu")
    return {"as_of_utc":"2026-12-24T00:00:00+00:00","transiting_planets":{
        name:{"house_from_lagna":house,"sign":f"S{house}","retrograde":False}
        for name,house in zip(names,houses)
    }}


def test_dasha_transit_synthesis_links_period_lords_to_life_areas():
    result=synthesize_dasha_transits(
        _periods(),_transits([1,2,3,4,7,6,10,11,12]),
        {"bhavesh":[
            {"lord":"Venus","owns_houses":[2,7],"lord_house":4},
            {"lord":"Saturn","owns_houses":[10,11],"lord_house":8}]})
    assert result["active_mahadasha"]=="Venus"
    assert result["active_antardasha"]=="Saturn"
    assert result["life_areas"]["marriage"]["dasha_lords"][0]["owns_relevant_houses"]==[2,7]
    assert any(x["graha"]=="Jupiter" for x in result["life_areas"]["marriage"]["transit_occupants_in_relevant_houses"])


def test_transit_house_inclusion_matches_all_domain_house_sets():
    domains={"wealth":{2,5,9,11},"career":{2,6,10,11},"marriage":{2,7,8,11,12}}
    for house in range(1,13):
        result=synthesize_dasha_transits(
            _periods(),_transits([house]*9),{"bhavesh":[]})
        for area,relevant in domains.items():
            hits=result["life_areas"][area]["transit_occupants_in_relevant_houses"]
            assert len(hits)==(9 if house in relevant else 0)
            assert all(hit["house"]==house for hit in hits)


def test_active_antardasha_must_belong_to_active_mahadasha():
    dasha={"active_mahadasha":"Venus","active_antardasha":"Saturn",
           "mahadasha_periods":[
               {"lord":"Venus","antardasha_periods":[{"lord":"Mercury"}]},
               {"lord":"Mars","antardasha_periods":[{"lord":"Saturn"}]}]}
    result=synthesize_dasha_transits(dasha,_transits([1]*9),{"bhavesh":[]})
    assert all(not area["dasha_lords"] for area in result["life_areas"].values())


def test_transit_optional_fields_are_safe_and_defaulted():
    transit={"transiting_planets":{"Jupiter":{"house_from_lagna":7}}}
    result=synthesize_dasha_transits(
        _periods(),transit,{"bhavesh":[]})
    hits=result["life_areas"]["marriage"]["transit_occupants_in_relevant_houses"]
    assert hits==[{"graha":"Jupiter","house":7,"sign":None,"retrograde":False}]
