from d9_marriage_engine import analyze_d9_marriage


def test_d9_marriage_analysis_returns_d1_d9_seventh_house_and_significators():
    planets = {
        name: {"sign_index": idx, "sign": ("Aries","Taurus","Gemini","Cancer","Leo","Virgo","Libra","Scorpio","Sagittarius","Capricorn","Aquarius","Pisces")[idx], "house": (idx % 12)+1}
        for idx,name in enumerate(("Sun","Moon","Mars","Mercury","Jupiter","Venus","Saturn","Rahu","Ketu"))
    }
    d9_planets = {name: dict(pos) for name,pos in planets.items()}
    result = analyze_d9_marriage({"sign_index":0}, planets,
        {"ascendant":{"sign_index":0,"sign":"Aries"},"planets":d9_planets})
    assert result["d1_seventh_house"]["sign"] == "Libra"
    assert result["d1_seventh_house"]["lord"] == "Venus"
    assert result["d9_seventh_house"]["lord"] == "Venus"
    assert "Venus" in result["significators"]
    assert result["interpretation_note"]

    assert len(result["d1_relationship_houses"]) == 4
    assert len(result["d9_relationship_houses"]) == 4
    assert {row["house"] for row in result["d1_relationship_houses"]} == {2, 7, 8, 12}
    assert {row["house"] for row in result["d9_relationship_houses"]} == {2, 7, 8, 12}
    assert result["significators"]["Venus"]["vargottama"] is True
    assert result["significators"]["Jupiter"]["d9"]["dignity"]
    assert {row["planet"] for row in result["cross_chart_planets"]} >= {"Venus", "Jupiter"}
