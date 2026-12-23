from dasha_transit_engine import synthesize_dasha_transits


def test_dasha_transit_synthesis_links_period_lords_to_life_areas():
    dasha = {
      "active_mahadasha":"Venus","active_antardasha":"Saturn",
      "mahadasha_periods":[{"lord":"Venus","antardasha_periods":[{"lord":"Saturn"}]}]
    }
    transit = {"as_of_utc":"2026-12-24T00:00:00+00:00","transiting_planets":{
      "Jupiter":{"house_from_lagna":7,"sign":"Libra","retrograde":False},
      "Saturn":{"house_from_lagna":10,"sign":"Capricorn","retrograde":True}
    }}
    bhavesh = {"bhavesh":[
      {"lord":"Venus","owns_houses":[2,7],"lord_house":4},
      {"lord":"Saturn","owns_houses":[10,11],"lord_house":8}
    ]}
    result = synthesize_dasha_transits(dasha,transit,bhavesh)
    assert result["active_mahadasha"] == "Venus"
    assert result["active_antardasha"] == "Saturn"
    assert result["life_areas"]["marriage"]["dasha_lords"][0]["owns_relevant_houses"] == [2,7]
    assert any(x["graha"]=="Jupiter" for x in result["life_areas"]["marriage"]["transit_occupants_in_relevant_houses"])
