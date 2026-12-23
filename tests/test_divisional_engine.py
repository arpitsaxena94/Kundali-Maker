import pytest

from divisional_engine import divisional_sign


@pytest.mark.parametrize(("longitude","division","offset","expected"), [
    (0, 7, 6, "Aries"),
    (30, 7, 6, "Scorpio"),
    (0, 10, 8, "Aries"),
    (30, 10, 8, "Capricorn"),
    (60, 10, 8, "Gemini"),
])
def test_parashari_divisional_start_signs(longitude, division, offset, expected):
    assert divisional_sign(longitude, division, offset)["sign"] == expected


def test_d10_part_boundary_advances_divisional_sign():
    assert divisional_sign(3.0, 10, 8)["sign"] == "Taurus"


def test_d7_part_boundary_advances_divisional_sign():
    assert divisional_sign(30.0 / 7.0, 7, 6)["sign"] == "Taurus"


def test_divisional_degree_is_scaled_within_part():
    result = divisional_sign(1.5, 10, 8)
    assert result["degree"] == pytest.approx(15.0)


def test_unsupported_division_rejected():
    with pytest.raises(ValueError):
        divisional_sign(0, 5, 0)


from divisional_engine import divisional_sign_special


@pytest.mark.parametrize(("longitude","division","expected"), [
    (0, 2, "Leo"), (15, 2, "Cancer"),
    (30, 2, "Cancer"), (45, 2, "Leo"),
    (0, 3, "Aries"), (10, 3, "Leo"), (20, 3, "Sagittarius"),
    (30, 3, "Taurus"), (0, 12, "Aries"), (2.5, 12, "Taurus"),
    (27.5, 12, "Pisces"),
])
def test_parashari_d2_d3_d12_sign_mapping(longitude, division, expected):
    assert divisional_sign_special(longitude, division)["sign"] == expected


def test_d2_even_sign_hora_order_is_reversed():
    assert divisional_sign_special(30, 2)["sign"] == "Cancer"
    assert divisional_sign_special(45, 2)["sign"] == "Leo"


def test_d12_part_boundary_advances_sign():
    assert divisional_sign_special(2.5, 12)["sign"] == "Taurus"


def test_special_division_rejects_unsupported_value():
    with pytest.raises(ValueError):
        divisional_sign_special(0, 9)


from divisional_engine import divisional_sign_advanced


@pytest.mark.parametrize(("longitude","division","expected"), [
    (0, 16, "Aries"), (30, 16, "Leo"), (60, 16, "Sagittarius"),
    (0, 20, "Aries"), (30, 20, "Sagittarius"), (60, 20, "Leo"),
    (0, 24, "Leo"), (30, 24, "Cancer"),
])
def test_parashari_d16_d20_d24_sign_mapping(longitude, division, expected):
    assert divisional_sign_advanced(longitude, division)["sign"] == expected


@pytest.mark.parametrize(("division","boundary"), [(16, 30/16), (20, 1.5), (24, 1.25)])
def test_advanced_division_part_boundary(division, boundary):
    first = divisional_sign_advanced(boundary - 1e-7, division)
    second = divisional_sign_advanced(boundary, division)
    assert second["division_part"] == first["division_part"] + 1
    assert second["sign_index"] == (first["sign_index"] + 1) % 12


def test_advanced_division_rejects_unsupported_value():
    with pytest.raises(ValueError):
        divisional_sign_advanced(0, 9)


from divisional_engine import divisional_sign_d30, build_d40_d45_chart


@pytest.mark.parametrize(("longitude","expected"), [
    (0, "Aries"), (4.999999, "Aries"), (5, "Aquarius"),
    (10, "Sagittarius"), (18, "Gemini"), (25, "Libra"),
    (30, "Taurus"), (35, "Virgo"), (42, "Pisces"),
    (50, "Capricorn"), (55, "Scorpio"),
])
def test_parashari_d30_unequal_segments(longitude, expected):
    assert divisional_sign_d30(longitude)["sign"] == expected


@pytest.mark.parametrize(("longitude","division","expected"), [
    (0, 40, "Aries"), (30, 40, "Libra"), (60, 40, "Aries"),
    (0, 45, "Aries"), (30, 45, "Leo"), (60, 45, "Sagittarius"),
])
def test_parashari_d40_d45_start_signs(longitude, division, expected):
    chart = build_d40_d45_chart(
        {"longitude": longitude},
        {"Sun": {"longitude": longitude, "retrograde": False}},
        division,
    )
    assert chart["ascendant"]["sign"] == expected
    assert chart["planets"]["Sun"]["sign"] == expected


@pytest.mark.parametrize(("division","boundary"), [(40, 0.75), (45, 30/45)])
def test_d40_d45_equal_part_boundary(division, boundary):
    chart_before = build_d40_d45_chart(
        {"longitude": boundary - 1e-7},
        {"Sun": {"longitude": boundary - 1e-7}}, division)
    chart_after = build_d40_d45_chart(
        {"longitude": boundary},
        {"Sun": {"longitude": boundary}}, division)
    assert chart_after["ascendant"]["division_part"] == chart_before["ascendant"]["division_part"] + 1
    assert chart_after["ascendant"]["sign_index"] == (chart_before["ascendant"]["sign_index"] + 1) % 12
