from bhavesh_engine import analyze_bhavesh


def pos(sign, house, retro=False):
    return {"sign_index":sign,"house":house,"sign":(
        "Aries","Taurus","Gemini","Cancer","Leo","Virgo","Libra","Scorpio",
        "Sagittarius","Capricorn","Aquarius","Pisces")[sign],"retrograde":retro}


def test_all_twelve_house_lords_are_resolved_for_taurus_ascendant():
    planets = {
        "Sun":pos(0,12), "Moon":pos(1,1), "Mars":pos(2,2),
        "Mercury":pos(3,3), "Jupiter":pos(4,4), "Venus":pos(5,5),
        "Saturn":pos(6,6), "Rahu":pos(7,7,True), "Ketu":pos(1,1,True)
    }
    strength = {name:{"dignity":"स्वराशि","combust":False} for name in planets}
    aspects = {"Sun":[{"target_house":2}]}
    result = analyze_bhavesh({"sign_index":1},planets,strength,aspects)
    assert len(result["bhavesh"]) == 12
    assert result["bhavesh"][0]["lord"] == "Venus"
    assert result["bhavesh"][1]["lord"] == "Mercury"
    assert result["bhavesh"][6]["lord"] == "Mars"
    assert set(result["life_areas"]) == {"wealth","career","marriage"}


def test_domain_reports_include_house_lord_strength_and_aspect_context():
    planets = {
        "Sun":pos(0,10), "Moon":pos(1,2), "Mars":pos(2,3),
        "Mercury":pos(3,4), "Jupiter":pos(4,5), "Venus":pos(5,6),
        "Saturn":pos(6,7), "Rahu":pos(7,8), "Ketu":pos(1,2)
    }
    strength = {name:{"dignity":"अन्य राशि","combust":False} for name in planets}
    aspects = {"Saturn":[{"target_house":10}]}
    result = analyze_bhavesh({"sign_index":0},planets,strength,aspects)
    career = result["life_areas"]["career"]
    assert career["title"] == "करियर और कर्म"
    tenth = next(x for x in career["factors"] if x["house"] == 10)
    assert tenth["lord"] == "Saturn"
    assert tenth["aspected_by"] == ["Saturn"]
