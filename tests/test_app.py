import base64
import math
import re
from pathlib import Path

import requests
import pytest

import app as web_app


class FakeResponse:
    def __init__(self, payload=None, *, status_code=200, headers=None, content=b""):
        self._payload = payload
        self.status_code = status_code
        self.headers = headers or {}
        self.content = content

    def raise_for_status(self):
        if self.status_code >= 400:
            error = requests.HTTPError(f"HTTP {self.status_code}")
            error.response = self
            raise error

    def json(self):
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


def setup_function():
    web_app.app.config.update(TESTING=True)


def test_horoscope_rejects_invalid_sign_without_calling_provider(monkeypatch):
    def unexpected_call(*args, **kwargs):
        raise AssertionError("Provider must not be called for invalid signs")

    monkeypatch.setattr(web_app.requests, "get", unexpected_call)
    response = web_app.app.test_client().get("/horoscope?sign=not-a-sign")
    assert response.status_code == 400
    assert "valid zodiac sign" in response.get_json()["error"]


def test_horoscope_returns_valid_provider_payload(monkeypatch):
    monkeypatch.setattr(
        web_app.requests, "get",
        lambda *args, **kwargs: FakeResponse({"sign": "taurus", "horoscope": "A calm day.", "date": "today"}),
    )
    response = web_app.app.test_client().get("/horoscope?sign=taurus")
    assert response.status_code == 200
    assert response.get_json()["horoscope"] == "A calm day."


def test_horoscope_timeout_returns_gateway_timeout(monkeypatch):
    def timeout(*args, **kwargs):
        raise requests.Timeout("private upstream details")

    monkeypatch.setattr(web_app.requests, "get", timeout)
    response = web_app.app.test_client().get("/horoscope?sign=taurus")
    assert response.status_code == 504
    assert "timed out" in response.get_json()["error"]
    assert "private upstream details" not in response.get_data(as_text=True)


def test_horoscope_rejects_unexpected_provider_payload(monkeypatch):
    monkeypatch.setattr(web_app.requests, "get", lambda *args, **kwargs: FakeResponse(["unexpected"]))
    response = web_app.app.test_client().get("/horoscope?sign=taurus")
    assert response.status_code == 502


def test_image_generation_rejects_get_requests():
    response = web_app.app.test_client().get("/generate-image?prompt=sunrise")
    assert response.status_code == 405


def test_image_generation_requires_configured_token(monkeypatch):
    monkeypatch.setattr(web_app, "HUGGING_FACE_TOKEN", None)
    response = web_app.app.test_client().post("/generate-image", json={"prompt": "sunrise"})
    assert response.status_code == 503
    assert "not configured" in response.get_json()["error"]


def test_image_request_connection_error_is_handled_without_unbound_response(monkeypatch):
    monkeypatch.setattr(web_app, "HUGGING_FACE_TOKEN", "test-token")

    def connection_error(*args, **kwargs):
        raise requests.ConnectionError("network unavailable")

    monkeypatch.setattr(web_app.requests, "post", connection_error)
    response = web_app.app.test_client().post("/generate-image", json={"prompt": "sunrise"})
    assert response.status_code == 502
    assert "Could not reach image generation service" in response.get_json()["error"]


def test_image_generation_returns_encoded_image_and_mime_type(monkeypatch):
    monkeypatch.setattr(web_app, "HUGGING_FACE_TOKEN", "test-token")
    image_bytes = b"fake-png-image"
    monkeypatch.setattr(
        web_app.requests, "post",
        lambda *args, **kwargs: FakeResponse(
            headers={"Content-Type": "image/png"}, content=image_bytes
        ),
    )
    response = web_app.app.test_client().post("/generate-image", json={"prompt": "sunrise"})
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["content_type"] == "image/png"
    assert base64.b64decode(payload["image_data"]) == image_bytes


def test_image_generation_rejects_oversized_prompt(monkeypatch):
    monkeypatch.setattr(web_app, "HUGGING_FACE_TOKEN", "test-token")
    response = web_app.app.test_client().post("/generate-image", json={"prompt": "x" * 1001})
    assert response.status_code == 400


def test_healthz_returns_ready():
    response = web_app.app.test_client().get("/healthz")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok", "database": "ok"}


def test_healthz_hides_database_failure_details(monkeypatch):
    class FailingSession:
        def execute(self, statement):
            raise RuntimeError("private database connection details")

        def rollback(self):
            pass

    class FailingDatabase:
        session = FailingSession()

    monkeypatch.setattr(web_app, "db", FailingDatabase())
    response = web_app.app.test_client().get("/healthz")
    assert response.status_code == 503
    assert response.get_json() == {"status": "unavailable"}
    assert b"private database connection details" not in response.data


def test_homepage_renders():
    response = web_app.app.test_client().get("/")
    assert response.status_code == 200
    assert "Live Kundli → Scientific Ephemeris Analysis".encode("utf-8") in response.data
    assert "Planetary Motion · कोणीय वेग".encode("utf-8") in response.data
    assert "AP · HP · GP Pattern Analysis".encode("utf-8") in response.data
    assert "Vimshottari Mahadasha · AP/HP/GP Duration Pattern".encode("utf-8") in response.data
    assert "Newtonian Gravitation".encode("utf-8") in response.data
    assert "D1 Planetary Angular Velocity".encode("utf-8") in response.data
    assert "Vimshottari Mahadasha Duration".encode("utf-8") in response.data
    assert "Trigonometry · Logarithm · Logistic — Live Kundli Metrics".encode("utf-8") in response.data
    assert "Trigonometric Angular Separation".encode("utf-8") in response.data
    assert "Planetary Angular Separation Matrix".encode("utf-8") in response.data
    assert "Logistic Transform · Planetary Motion Index".encode("utf-8") in response.data
    assert "Logarithmic Scale · Gravitational Force".encode("utf-8") in response.data
    assert b"Horoscope & Image Generator" in response.data
    assert b"Generate Vedic Kundli" in response.data
    assert b"kundliForm.addEventListener" in response.data
    assert b"/api/kundli/report.pdf" in response.data
    assert b"My Kundli Account" in response.data
    assert b"Save to My Kundlis" in response.data
    assert "अष्टकवर्ग — भिन्नाष्टकवर्ग और सर्वाष्टकवर्ग".encode("utf-8") in response.data
    assert "अष्टकवर्ग पिण्ड साधना — राशि, ग्रह और शोध्य पिण्ड".encode("utf-8") in response.data
    assert "सर्वाष्टकवर्ग".encode("utf-8") in response.data
    assert "त्रिकोण SAV".encode("utf-8") in response.data
    assert "एकाधिपत्य SAV".encode("utf-8") in response.data
    assert "विंशोत्तरी दशा — धन, करियर और विवाह समय-संकेत".encode("utf-8") in response.data
    assert "त्रिकोण BAV".encode("utf-8") in response.data
    assert "वर्तमान महादशा / अंतर्दशा".encode("utf-8") in response.data
    assert "आंशिक योग".encode("utf-8") in response.data
    assert "अभी शामिल नहीं".encode("utf-8") in response.data
    assert "पूर्ण षड्बल या ग्रहों की अंतिम रैंकिंग नहीं".encode("utf-8") in response.data
    assert "ग्रह मैत्री".encode("utf-8") in response.data
    assert "graha_friendships_d1".encode("utf-8") in response.data
    assert "पंचधा मैत्री".encode("utf-8") in response.data
    assert "D1 + D9 विवाह / साझेदारी विश्लेषण".encode("utf-8") in response.data
    assert "D1/D9 तुलना".encode("utf-8") in response.data
    assert "D10 · दशमांश — करियर / कर्म विश्लेषण".encode("utf-8") in response.data
    assert "D7 · सप्तमांश — संतान / सृजन संकेत".encode("utf-8") in response.data
    assert "D2 · होरा — धन एवं संसाधन".encode("utf-8") in response.data
    assert "D3 · द्रेष्काण — पराक्रम एवं सहोदर".encode("utf-8") in response.data
    assert "D12 · द्वादशांश — माता-पिता एवं वंश".encode("utf-8") in response.data
    assert "D16 · षोडशांश — सुख-सुविधाएँ".encode("utf-8") in response.data
    assert "D20 · विंशांश — साधना एवं आध्यात्मिकता".encode("utf-8") in response.data
    assert "D24 · चतुर्विंशांश — शिक्षा एवं विद्या".encode("utf-8") in response.data
    assert "D30 · त्रिंशांश — चुनौतियाँ एवं सावधानी".encode("utf-8") in response.data
    assert "D40 · खवेदांश — वंशगत प्रभाव".encode("utf-8") in response.data
    assert "D45 · अक्षवेदांश — चरित्र एवं संस्कार".encode("utf-8") in response.data
    assert "D60 · षष्ट्यंश — सूक्ष्म पारंपरिक संकेत".encode("utf-8") in response.data
    assert "D60 ग्रह स्थिति · षष्ट्यंश नाम".encode("utf-8") in response.data
    assert b"Download Analytics CSV" in response.data
    assert b"kundli-planet-analytics.csv" in response.data
    assert b"House Occupancy" in response.data
    assert b"API Connector Matrix" in response.data
    assert b"Geometric Yantra" in response.data
    assert b"Planetary Cycle" in response.data
    assert b"Mahadasha Gantt Timeline" in response.data
    assert b"Dasha Calendar" in response.data
    assert b"Vimshottari 120y" in response.data
    assert "षड्बल संकेतक (प्रारंभिक घटक)".encode("utf-8") in response.data
    assert "भावबल संकेतक · 12 भाव".encode("utf-8") in response.data
    assert "अष्टकवर्ग गणना ऑडिट".encode("utf-8") in response.data
    assert "वर्तमान गोचर — लाहिड़ी / निरयन".encode("utf-8") in response.data
    assert "दशा + गोचर संयुक्त संकेत".encode("utf-8") in response.data


def test_d1_rejects_non_json_payload():
    response = web_app.app.test_client().post(
        "/api/kundli/d1", data="not-json", content_type="text/plain"
    )
    assert response.status_code == 400


def test_d1_reports_missing_fields():
    response = web_app.app.test_client().post(
        "/api/kundli/d1", json={"birth_datetime": "2001-08-14T05:30:00+05:30"}
    )
    assert response.status_code == 400
    assert set(response.get_json()["missing_fields"]) == {"latitude", "longitude"}


def test_d1_returns_chart_when_engine_succeeds(monkeypatch):
    expected = {"ascendant": {"sign": "Taurus"}, "planets": {}}

    def fake_calculate_chart(**kwargs):
        assert kwargs == {
            "birth_datetime": "2001-08-14T05:30:00+05:30",
            "latitude": 19.076,
            "longitude": 72.8777,
        }
        return expected

    monkeypatch.setattr(web_app, "calculate_chart", fake_calculate_chart)
    response = web_app.app.test_client().post(
        "/api/kundli/d1",
        json={
            "birth_datetime": "2001-08-14T05:30:00+05:30",
            "latitude": 19.076,
            "longitude": 72.8777,
        },
    )
    assert response.status_code == 200
    assert response.get_json() == expected


def test_d1_returns_400_for_chart_input_error(monkeypatch):
    def raise_input_error(**kwargs):
        raise web_app.ChartInputError("latitude must be between -90 and 90")

    monkeypatch.setattr(web_app, "calculate_chart", raise_input_error)
    response = web_app.app.test_client().post(
        "/api/kundli/d1",
        json={
            "birth_datetime": "2001-08-14T05:30:00+05:30",
            "latitude": 120,
            "longitude": 72,
        },
    )
    assert response.status_code == 400
    assert "latitude" in response.get_json()["error"]


def test_d1_hides_unexpected_engine_exception(monkeypatch):
    def raise_runtime_error(**kwargs):
        raise RuntimeError("private internal detail")

    monkeypatch.setattr(web_app, "calculate_chart", raise_runtime_error)
    response = web_app.app.test_client().post(
        "/api/kundli/d1",
        json={
            "birth_datetime": "2001-08-14T05:30:00+05:30",
            "latitude": 19.076,
            "longitude": 72.8777,
        },
    )
    assert response.status_code == 500
    assert "private internal detail" not in response.get_data(as_text=True)


def test_location_search_returns_sanitized_place_results(monkeypatch):
    monkeypatch.setattr(
        web_app.requests, "get",
        lambda *args, **kwargs: FakeResponse([{
            "name": "Jhansi", "display_name": "Jhansi, Uttar Pradesh, India",
            "lat": "25.4484", "lon": "78.5685", "importance": 0.7
        }]),
    )
    response = web_app.app.test_client().get("/api/location/search?q=Jhansi")
    assert response.status_code == 200
    result = response.get_json()["results"][0]
    assert result == {
        "name": "Jhansi", "display_name": "Jhansi, Uttar Pradesh, India",
        "lat": "25.4484", "lon": "78.5685"
    }


def test_location_search_rejects_short_query_without_provider_call(monkeypatch):
    def unexpected_call(*args, **kwargs):
        raise AssertionError("Geocoder must not be called for short queries")
    monkeypatch.setattr(web_app.requests, "get", unexpected_call)
    response = web_app.app.test_client().get("/api/location/search?q=Jh")
    assert response.status_code == 400


def test_birth_timezone_uses_offset_at_birth_time(monkeypatch):
    import sys
    import types
    class FakeTimezoneFinder:
        def timezone_at(self, *, lat, lng):
            assert lat == 40.7 and lng == -74.0
            return "America/New_York"
    monkeypatch.setitem(sys.modules, "timezonefinder", types.SimpleNamespace(TimezoneFinder=FakeTimezoneFinder))
    response = web_app.app.test_client().get(
        "/api/location/timezone?lat=40.7&lon=-74.0&date=2024-07-01&time=12:00"
    )
    assert response.status_code == 200
    assert response.get_json() == {"timezone": "America/New_York", "utc_offset": "-04:00"}


def test_birth_timezone_rejects_invalid_coordinates():
    response = web_app.app.test_client().get(
        "/api/location/timezone?lat=100&lon=0&date=2024-01-01"
    )
    assert response.status_code == 400


def test_kundli_pdf_report_returns_pdf(monkeypatch):
    chart = {
        "birth": {"latitude": 25.4, "longitude": 78.5},
        "ascendant": {"sign": "Taurus", "degree_text": "10 degrees"},
        "planets": {"Sun": {"sign": "Aries", "degree": 1, "minute": 2,
                             "nakshatra": {"name": "Ashwini", "pada": 1}, "house": 12}},
        "navamsha_d9": {"ascendant": {"sign": "Leo"},
                        "planets": {"Sun": {"sign": "Aries", "house": 9}}},
        "vimshottari_dasha": {"birth_nakshatra": "Ashwini", "birth_nakshatra_lord": "Ketu",
                              "mahadasha_periods": [{"lord": "Ketu", "start_date": "2000-01-01T00:00:00+00:00",
                                                     "end_date": "2007-01-01T00:00:00+00:00"}]},
        "ashtakavarga_d1": {
            "sarvashtakavarga": {
                "total_bindus": 337,
                "by_house": [{"house": i + 1, "sign": "Aries", "bindus": 28}
                             for i in range(12)],
            },
            "bhinna_ashtakavarga": {
                planet: {"by_house": [{"house": i + 1, "sign": "Aries", "bindus": 4}
                                      for i in range(12)]}
                for planet in ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
            },
            "interpretation_note": "Traditional bindu indicators.",
        },
        "ashtakavarga_pinda_d1": {
            "default_variant": "prose_reading",
            "note": "Pinda variant note.",
            "variants": {
                "prose_reading": {"by_planet": {
                    planet: {"rashi_pinda": 20, "graha_pinda": 10, "shodhya_pinda": 30}
                    for planet in ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
                }},
                "parenthetical_table_reading": {"by_planet": {
                    planet: {"rashi_pinda": 18, "graha_pinda": 12, "shodhya_pinda": 30}
                    for planet in ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
                }},
            },
        },
        "ashtakavarga_shodhana_d1": {
            "note": "Shodhana note.",
            "trikona_shodhana": {"sarvashtakavarga": {
                "by_house": [{"house": i+1, "sign": "Aries", "bindus": 12}
                             for i in range(12)]
            }},
            "ekadhipatya_shodhana": {"sarvashtakavarga": {
                "by_house": [{"house": i+1, "sign": "Aries", "bindus": 8}
                             for i in range(12)]
            }},
        },
    }
    monkeypatch.setattr(web_app, "calculate_chart", lambda **kwargs: chart)
    monkeypatch.setattr(web_app, "build_divisional_chart", lambda asc, planets, division, start: {
        "division": f"D{division}",
        "ascendant": {"sign": "Taurus"},
        "planets": {"Sun": {"sign": "Aries", "degree": 1.25, "house": 12}},
    })
    monkeypatch.setattr(web_app, "analyze_d7", lambda division_chart: {
        "focus_houses": [], "note": "D7 report note."
    })
    monkeypatch.setattr(web_app, "analyze_d10", lambda division_chart: {
        "focus_houses": [], "note": "D10 report note."
    })
    special_calls = []
    def fake_special_chart(asc, planets, division):
        special_calls.append(division)
        return {
            "division": f"D{division}",
            "ascendant": {"sign": "Taurus"},
            "planets": {"Sun": {"sign": "Aries", "degree": 1.25, "house": 12}},
        }
    monkeypatch.setattr(web_app, "build_special_divisional_chart", fake_special_chart)
    for analyzer_name in ("analyze_d2", "analyze_d3", "analyze_d12"):
        monkeypatch.setattr(web_app, analyzer_name, lambda division_chart: {
            "focus_houses": [], "note": "Additional varga report note."
        })
    response = web_app.app.test_client().post("/api/kundli/report.pdf", json={
        "name": "Test", "birth_place": "Jhansi",
        "birth_datetime": "2000-01-01T05:30:00+05:30",
        "latitude": 25.4, "longitude": 78.5,
    })
    assert response.status_code == 200
    assert response.mimetype == "application/pdf"
    assert response.data.startswith(b"%PDF")
    assert b"/Title (Vedic Kundli Report)" in response.data
    assert b"/Author (Kundali Maker)" in response.data
    assert special_calls == [2, 3, 12]


def test_kundalini_chakra_and_material_chemistry_are_integrated_in_ui_and_pdf():
    source = open(web_app.__file__, encoding="utf-8").read()
    for label in (
        "Kundalini Chakra", "Muladhara", "Svadhisthana", "Manipura",
        "Anahata", "Vishuddha", "Ajna", "Sahasrara",
        "D1 Rashi Tattva Profile", "Chakra-wise Comparative Kundli",
        "D1 · Rashi", "D9 · Navamsha", "D7 · Saptamsha", "D10 · Dashamsha",
        "chart.navamsha_d9", "chart.saptamsha_d7", "chart.dashamsha_d10",
        "प्रतीकात्मक ग्रह", "Saturn", "Ketu",
        "Chakra–Graha–Nakshatra–Pada Correlation Matrix", "nak.name", "nak.pada", "nak.lord",
        "27 समान नक्षत्र", "प्रत्येक 13°20′", "प्रत्येक 3°20′",
        "Chakra–Graha–Nakshatra–Pada × Vimshottari Dasha Timeline",
        "antardasha_periods", "duration_years", "Antardasha · अनुपातिक timeline",
        "chakraByDashaLord", "segment की चौड़ाई Antardasha duration_years",
        "Interactive Dasha–Nakshatra–Graha Heatmap", "dashaGrahas", "heatmapMapped",
        "Mapped chakra–graha links", "D1 grahas with nakshatra data",
        "Statistical Distribution · Mapping counts", "hand-authored mapping table",
        "Vimshottari 120-Year Cycle", "km-cycle-ring", "kmBackToTop",
        "Workspace Library", "km-library", "km-footer", "km-reveal",
        "prefers-reduced-motion", "IntersectionObserver", "parallax atmosphere", "Material Chemistry",
        "Calcium (Ca)", "Iron (Fe)", "Magnesium (Mg)",
        "Sodium (Na) / Potassium (K)", "Iodine (I)", "Zinc (Zn)",
        "not chemical constituents of chakras",
    ):
        assert label in source
    assert 'section_heading("Kundalini Chakra & Elemental Chemistry", "section-chakra")' in source
    assert '"Human-body elements and materials"' in source
    assert "chakra practices cannot diagnose mineral or iodine deficiency" in source.lower()


def test_kundli_pdf_uses_print_friendly_page_chrome_and_spacing():
    source = open(web_app.__file__, encoding="utf-8").read()
    assert "def draw_page_chrome(canvas, document):" in source
    assert 'canvas.drawString(16*mm, page_height - 9*mm, "KUNDALI MAKER")' in source
    assert 'canvas.drawRightString(page_width - 16*mm, 9*mm, f"Page {document.page}")' in source
    assert "topMargin=20*mm, bottomMargin=19*mm" in source
    assert 'styles["Heading2"].keepWithNext = 1' in source
    assert "onFirstPage=draw_page_chrome, onLaterPages=draw_page_chrome" in source
    assert 'styles["Heading2"].textColor = colors.HexColor("#24518a")' in source
    assert '("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#f5f8fc")])' in source
    assert source.count('Table(rows, repeatRows=1') >= 1
    assert 'section_heading("Contents", "report-contents")' in source
    assert 'canvas.drawString(16*mm, 9*mm, "Contents")' in source
    assert 'canvas.linkRect("", "report-contents", (16*mm, 6*mm, 42*mm, 12*mm), relative=0, thickness=0)' in source
    assert 'self.canv.bookmarkPage(self.bookmark)' in source
    assert "self.canv.addOutlineEntry(" in source
    assert "level=self.level, closed=False" in source
    assert "from reportlab.platypus.tableofcontents import TableOfContents" in source
    assert "toc = TableOfContents()" in source
    assert "toc.levelStyles = [toc_style, toc_sub_style]" in source
    assert "self.level = level" in source
    assert "level=self.level" in source
    assert "flowable.level, flowable.getPlainText(), self.page, flowable.bookmark" in source
    assert 'section_heading("Ashtakavarga Shodhana (SAV)", "section-shodhana", level=1)' in source
    assert 'section_heading("Ashtakavarga Pinda Sadhana", "section-pinda", level=1)' in source
    assert "doc.multiBuild(story, onFirstPage=draw_page_chrome, onLaterPages=draw_page_chrome)" in source
    assert 'section-dasha' in source and 'section-ashtakavarga' in source



def test_account_registration_login_and_saved_kundli_isolation():
    import uuid

    client = web_app.app.test_client()
    csrf_response = client.get("/api/auth/csrf")
    assert csrf_response.status_code == 200
    csrf = csrf_response.get_json()["csrf_token"]
    headers = {"X-CSRF-Token": csrf}
    email = f"test-{uuid.uuid4().hex}@example.com"
    registered = client.post("/api/auth/register", json={
        "display_name": "Test User", "email": email, "password": "StrongPass123!"
    }, headers=headers)
    assert registered.status_code == 201
    csrf = registered.get_json()["csrf_token"]
    headers["X-CSRF-Token"] = csrf
    assert client.get("/api/auth/me").get_json()["user"]["email"] == email

    chart = {"ascendant": {"sign": "Taurus"}, "planets": {"Sun": {"sign": "Aries"}}}
    saved = client.post("/api/kundlis", json={
        "title": "Test Kundli", "birth_datetime": "2000-01-01T05:30:00+05:30",
        "birth_place": "Jhansi, India", "latitude": 25.4484, "longitude": 78.5685,
        "chart": chart
    }, headers=headers)
    assert saved.status_code == 201
    kundli_id = saved.get_json()["id"]
    listing = client.get("/api/kundlis")
    assert listing.status_code == 200
    assert listing.get_json()["kundlis"][0]["title"] == "Test Kundli"
    detail = client.get(f"/api/kundlis/{kundli_id}")
    assert detail.status_code == 200
    assert detail.get_json()["chart"] == chart

    # A saved chart must remain in the database after the browser session ends.
    logout = client.post("/api/auth/logout", json={}, headers=headers)
    assert logout.status_code == 200
    fresh_csrf = client.get("/api/auth/csrf").get_json()["csrf_token"]
    login = client.post("/api/auth/login", json={
        "email": email, "password": "StrongPass123!"
    }, headers={"X-CSRF-Token": fresh_csrf})
    assert login.status_code == 200
    assert client.get(f"/api/kundlis/{kundli_id}").get_json()["chart"] == chart
    csrf = login.get_json()["csrf_token"]
    headers["X-CSRF-Token"] = csrf

    other_client = web_app.app.test_client()
    assert other_client.get(f"/api/kundlis/{kundli_id}").status_code == 401
    other_csrf = other_client.get("/api/auth/csrf").get_json()["csrf_token"]
    other_registered = other_client.post("/api/auth/register", json={
        "email": f"other-{uuid.uuid4().hex}@example.com",
        "password": "OtherStrongPass123!"
    }, headers={"X-CSRF-Token": other_csrf})
    assert other_registered.status_code == 201
    assert other_client.get(f"/api/kundlis/{kundli_id}").status_code == 404

    delete = client.post(f"/api/kundlis/{kundli_id}/delete", json={},
                         headers={"X-CSRF-Token": csrf})
    assert delete.status_code == 200
    assert client.get(f"/api/kundlis/{kundli_id}").status_code == 404


def test_account_registration_rejects_weak_password():
    client = web_app.app.test_client()
    csrf = client.get("/api/auth/csrf").get_json()["csrf_token"]
    response = client.post("/api/auth/register", json={
        "email": "weak-password@example.com", "password": "short"
    }, headers={"X-CSRF-Token": csrf})
    assert response.status_code == 400



def test_auth_login_logout_and_session_rotation():
    import uuid

    client = web_app.app.test_client()
    csrf = client.get("/api/auth/csrf").get_json()["csrf_token"]
    email = f"auth-flow-{uuid.uuid4().hex}@example.com"
    password = "StrongPass123!"
    registered = client.post("/api/auth/register", json={
        "display_name": "Auth Flow", "email": email, "password": password
    }, headers={"X-CSRF-Token": csrf})
    assert registered.status_code == 201
    original_csrf = registered.get_json()["csrf_token"]
    assert client.get("/api/auth/me").get_json()["user"]["email"] == email

    logout = client.post("/api/auth/logout", json={},
                         headers={"X-CSRF-Token": original_csrf})
    assert logout.status_code == 200
    assert logout.get_json()["ok"] is True
    assert client.get("/api/auth/me").get_json()["user"] is None

    fresh_csrf = client.get("/api/auth/csrf").get_json()["csrf_token"]
    login = client.post("/api/auth/login", json={
        "email": email.upper(), "password": password
    }, headers={"X-CSRF-Token": fresh_csrf})
    assert login.status_code == 200
    payload = login.get_json()
    assert payload["user"]["email"] == email
    assert payload["csrf_token"] != fresh_csrf
    assert client.get("/api/auth/me").get_json()["user"]["email"] == email

    bad_login = client.post("/api/auth/login", json={
        "email": email, "password": "WrongPassword123!"
    }, headers={"X-CSRF-Token": payload["csrf_token"]})
    assert bad_login.status_code == 401
    assert client.get("/api/auth/me").get_json()["user"]["email"] == email


def test_auth_mutations_require_valid_csrf_token():
    import uuid

    client = web_app.app.test_client()
    email = f"csrf-check-{uuid.uuid4().hex}@example.com"
    response = client.post("/api/auth/register", json={
        "email": email, "password": "StrongPass123!"
    })
    assert response.status_code == 400

    csrf = client.get("/api/auth/csrf").get_json()["csrf_token"]
    invalid = client.post("/api/auth/register", json={
        "email": "csrf-check@example.com", "password": "StrongPass123!"
    }, headers={"X-CSRF-Token": "not-the-token"})
    assert invalid.status_code == 400

    valid = client.post("/api/auth/register", json={
        "email": "csrf-check@example.com", "password": "StrongPass123!"
    }, headers={"X-CSRF-Token": csrf})
    assert valid.status_code == 201


def test_session_cookie_security_attributes():
    import uuid

    client = web_app.app.test_client()
    email = f"cookie-check-{uuid.uuid4().hex}@example.com"
    csrf = client.get("/api/auth/csrf").get_json()["csrf_token"]
    response = client.post("/api/auth/register", json={
        "email": email, "password": "StrongPass123!"
    }, headers={"X-CSRF-Token": csrf})
    assert response.status_code == 201
    cookie_headers = response.headers.getlist("Set-Cookie")
    session_cookie = next(value for value in cookie_headers if value.startswith("session="))
    assert "HttpOnly" in session_cookie
    assert "SameSite=Lax" in session_cookie
    assert web_app.app.config["SESSION_COOKIE_HTTPONLY"] is True
    assert web_app.app.config["SESSION_COOKIE_SAMESITE"] == "Lax"
    assert web_app.app.config["PERMANENT_SESSION_LIFETIME"] == 60 * 60 * 24 * 14

def test_source_does_not_contain_hardcoded_hugging_face_token():
    source = Path(web_app.__file__).read_text()
    assert re.search(r"hf_[A-Za-z0-9]{20,}", source) is None

def test_saved_kundli_endpoints_enforce_auth_csrf_and_input_limits():
    import uuid

    client = web_app.app.test_client()
    assert client.get("/api/kundlis").status_code == 401
    assert client.post("/api/kundlis", json={}).status_code == 401

    csrf = client.get("/api/auth/csrf").get_json()["csrf_token"]
    email = f"save-guards-{uuid.uuid4().hex}@example.com"
    registered = client.post("/api/auth/register", json={
        "email": email, "password": "StrongPass123!"
    }, headers={"X-CSRF-Token": csrf})
    assert registered.status_code == 201
    csrf = registered.get_json()["csrf_token"]
    headers = {"X-CSRF-Token": csrf}

    valid_payload = {
        "title": "Guard Test",
        "birth_datetime": "2000-01-01T05:30:00+05:30",
        "birth_place": "Jhansi",
        "latitude": 25.4484,
        "longitude": 78.5685,
        "chart": {"ascendant": {"sign": "Taurus"}}
    }

    # Saving and deleting are state-changing operations and require CSRF.
    assert client.post("/api/kundlis", json=valid_payload).status_code == 400
    saved = client.post("/api/kundlis", json=valid_payload, headers=headers)
    assert saved.status_code == 201
    kundli_id = saved.get_json()["id"]
    assert client.post(
        f"/api/kundlis/{kundli_id}/delete", json={}
    ).status_code == 400

    invalid_chart = dict(valid_payload, chart=[])
    assert client.post(
        "/api/kundlis", json=invalid_chart, headers=headers
    ).status_code == 400

    invalid_coordinates = dict(valid_payload, latitude=91)
    assert client.post(
        "/api/kundlis", json=invalid_coordinates, headers=headers
    ).status_code == 400

    missing_birth_time = dict(valid_payload, birth_datetime="")
    assert client.post(
        "/api/kundlis", json=missing_birth_time, headers=headers
    ).status_code == 400

    oversized_chart = dict(valid_payload, chart={"payload": "x" * 1_000_001})
    assert client.post(
        "/api/kundlis", json=oversized_chart, headers=headers
    ).status_code == 413

    deleted = client.post(
        f"/api/kundlis/{kundli_id}/delete", json={}, headers=headers
    )
    assert deleted.status_code == 200
    assert client.get(f"/api/kundlis/{kundli_id}").status_code == 404

@pytest.mark.parametrize(("payload", "expected_error"), [
    (
        {"birth_datetime": "2001-08-14T05:30:00", "latitude": 25.4484, "longitude": 78.5685},
        "timezone offset",
    ),
    (
        {"birth_datetime": "not-a-date", "latitude": 25.4484, "longitude": 78.5685},
        "valid ISO-8601",
    ),
    (
        {"birth_datetime": "2001-08-14T05:30:00+05:30", "latitude": float("inf"), "longitude": 78.5685},
        "finite number",
    ),
    (
        {"birth_datetime": "2001-08-14T05:30:00+05:30", "latitude": 25.4484, "longitude": float("nan")},
        "finite number",
    ),
    (
        {"birth_datetime": "2001-08-14T05:30:00+05:30", "latitude": 91, "longitude": 78.5685},
        "between -90 and 90",
    ),
    (
        {"birth_datetime": "2001-08-14T05:30:00+05:30", "latitude": 25.4484, "longitude": 181},
        "between -180 and 180",
    ),
])
def test_d1_api_returns_safe_400_for_invalid_birth_inputs(payload, expected_error):
    response = web_app.app.test_client().post("/api/kundli/d1", json=payload)
    assert response.status_code == 400
    assert expected_error in response.get_json()["error"]



def test_saved_kundli_rejects_invalid_or_timezone_naive_birth_datetime():
    import uuid

    client = web_app.app.test_client()
    csrf = client.get("/api/auth/csrf").get_json()["csrf_token"]
    registered = client.post("/api/auth/register", json={
        "email": f"saved-date-{uuid.uuid4().hex}@example.com",
        "password": "StrongPass123!"
    }, headers={"X-CSRF-Token": csrf})
    assert registered.status_code == 201
    headers = {"X-CSRF-Token": registered.get_json()["csrf_token"]}
    payload = {
        "title": "Date validation",
        "birth_datetime": "not-a-date",
        "birth_place": "Jhansi",
        "latitude": 25.4484,
        "longitude": 78.5685,
        "chart": {"ascendant": {"sign": "Taurus"}}
    }
    malformed = client.post("/api/kundlis", json=payload, headers=headers)
    assert malformed.status_code == 400
    assert "ISO-8601" in malformed.get_json()["error"]

    payload["birth_datetime"] = "2000-01-01T05:30:00"
    missing_offset = client.post("/api/kundlis", json=payload, headers=headers)
    assert missing_offset.status_code == 400
    assert "timezone offset" in missing_offset.get_json()["error"]

    payload["birth_datetime"] = "2000-01-01T05:30:00+05:30"
    valid = client.post("/api/kundlis", json=payload, headers=headers)
    assert valid.status_code == 201


@pytest.mark.parametrize(("email", "password"), [
    ("not-an-email", "StrongPass123!"),
    ("missing-domain@example", "StrongPass123!"),
    ("valid@example.com", "short"),
    ("valid@example.com", "x" * 129),
])
def test_account_registration_rejects_invalid_email_and_password_lengths(email, password):
    import uuid

    client = web_app.app.test_client()
    csrf = client.get("/api/auth/csrf").get_json()["csrf_token"]
    response = client.post("/api/auth/register", json={
        "email": email if email != "valid@example.com" else f"{uuid.uuid4().hex}@example.com",
        "password": password,
    }, headers={"X-CSRF-Token": csrf})
    assert response.status_code == 400


def test_account_registration_normalizes_email_and_rejects_duplicate_account():
    import uuid

    client = web_app.app.test_client()
    csrf = client.get("/api/auth/csrf").get_json()["csrf_token"]
    email = f"Duplicate-{uuid.uuid4().hex}@Example.com"
    first = client.post("/api/auth/register", json={
        "email": email, "password": "StrongPass123!", "display_name": "First"
    }, headers={"X-CSRF-Token": csrf})
    assert first.status_code == 201
    assert first.get_json()["user"]["email"] == email.lower()

    second_client = web_app.app.test_client()
    second_csrf = second_client.get("/api/auth/csrf").get_json()["csrf_token"]
    duplicate = second_client.post("/api/auth/register", json={
        "email": email.upper(), "password": "AnotherStrong123!"
    }, headers={"X-CSRF-Token": second_csrf})
    assert duplicate.status_code == 409
    assert "already exists" in duplicate.get_json()["error"]


def test_login_throttles_after_five_failed_attempts_and_resets_after_success():
    import uuid

    client = web_app.app.test_client()
    email = f"login-throttle-{uuid.uuid4().hex}@example.com"
    password = "StrongPass123!"
    csrf = client.get("/api/auth/csrf").get_json()["csrf_token"]
    registered = client.post("/api/auth/register", json={
        "email": email, "password": password
    }, headers={"X-CSRF-Token": csrf})
    assert registered.status_code == 201

    csrf = client.get("/api/auth/csrf").get_json()["csrf_token"]
    headers = {"X-CSRF-Token": csrf}
    for _ in range(2):
        failed = client.post("/api/auth/login", json={
            "email": email, "password": "WrongPassword123!"
        }, headers=headers)
        assert failed.status_code == 401

    # A valid login clears prior failures for this email/IP pair.
    successful = client.post("/api/auth/login", json={
        "email": email, "password": password
    }, headers=headers)
    assert successful.status_code == 200

    csrf = successful.get_json()["csrf_token"]
    headers = {"X-CSRF-Token": csrf}
    for _ in range(5):
        failed = client.post("/api/auth/login", json={
            "email": email, "password": "WrongPassword123!"
        }, headers=headers)
        assert failed.status_code == 401

    blocked = client.post("/api/auth/login", json={
        "email": email, "password": password
    }, headers=headers)
    assert blocked.status_code == 429
    assert "15 minutes" in blocked.get_json()["error"]


def test_login_throttle_persists_across_sessions_and_is_scoped_to_email_ip_pair():
    import uuid

    email = f"throttle-scope-{uuid.uuid4().hex}@example.com"
    other_email = f"other-{uuid.uuid4().hex}@example.com"
    password = "StrongPass123!"

    def register(client, address):
        csrf = client.get("/api/auth/csrf").get_json()["csrf_token"]
        response = client.post("/api/auth/register", json={
            "email": address, "password": password
        }, headers={"X-CSRF-Token": csrf})
        assert response.status_code == 201

    client = web_app.app.test_client()
    register(client, email)
    register(client, other_email)

    csrf = client.get("/api/auth/csrf").get_json()["csrf_token"]
    headers = {"X-CSRF-Token": csrf}
    for _ in range(5):
        response = client.post("/api/auth/login", json={
            "email": email, "password": "WrongPassword123!"
        }, headers=headers)
        assert response.status_code == 401

    # A fresh browser session from the same IP must still be throttled.
    fresh_session = web_app.app.test_client()
    fresh_csrf = fresh_session.get("/api/auth/csrf").get_json()["csrf_token"]
    blocked = fresh_session.post("/api/auth/login", json={
        "email": email, "password": password
    }, headers={"X-CSRF-Token": fresh_csrf})
    assert blocked.status_code == 429

    # The limit is scoped to the email/IP pair, not shared by every account.
    other_csrf = fresh_session.get("/api/auth/csrf").get_json()["csrf_token"]
    other_login = fresh_session.post("/api/auth/login", json={
        "email": other_email, "password": password
    }, headers={"X-CSRF-Token": other_csrf})
    assert other_login.status_code == 200


def test_login_throttle_prunes_expired_records_for_all_fingerprints():
    from datetime import datetime, timedelta, timezone
    import uuid

    stale_fingerprint = uuid.uuid4().hex + ("0" * 32)
    stale = web_app.LoginFailure(
        fingerprint=stale_fingerprint,
        attempted_at=datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=16),
    )
    with web_app.app.app_context():
        web_app.db.session.add(stale)
        web_app.db.session.commit()

    client = web_app.app.test_client()
    csrf = client.get("/api/auth/csrf").get_json()["csrf_token"]
    response = client.post("/api/auth/login", json={
        "email": f"cleanup-{uuid.uuid4().hex}@example.com",
        "password": "wrong-password",
    }, headers={"X-CSRF-Token": csrf})
    assert response.status_code == 401

    with web_app.app.app_context():
        remaining = web_app.LoginFailure.query.filter_by(
            fingerprint=stale_fingerprint
        ).count()
        assert remaining == 0


def test_login_failures_store_only_hmac_fingerprint_not_raw_identity():
    import uuid

    email = f"private-login-{uuid.uuid4().hex}@example.com"
    client = web_app.app.test_client()
    csrf = client.get("/api/auth/csrf").get_json()["csrf_token"]
    failed = client.post("/api/auth/login", json={
        "email": email, "password": "WrongPassword123!"
    }, headers={"X-CSRF-Token": csrf})
    assert failed.status_code == 401

    with web_app.app.app_context():
        records = web_app.LoginFailure.query.order_by(
            web_app.LoginFailure.id.desc()
        ).limit(1).all()
        assert len(records) == 1
        fingerprint = records[0].fingerprint
        assert len(fingerprint) == 64
        assert all(char in "0123456789abcdef" for char in fingerprint)
        assert email not in fingerprint
        assert "127.0.0.1" not in fingerprint


def test_password_reset_hashes_token_is_single_use_and_revokes_old_sessions(monkeypatch):
    import uuid
    from datetime import datetime, timezone, timedelta
    from werkzeug.security import check_password_hash

    email = f"password-reset-{uuid.uuid4().hex}@example.com"
    old_password = "OldStrongPass123!"
    new_password = "NewStrongPass456!"
    client = web_app.app.test_client()
    csrf = client.get("/api/auth/csrf").get_json()["csrf_token"]
    registered = client.post("/api/auth/register", json={
        "email": email, "password": old_password
    }, headers={"X-CSRF-Token": csrf})
    assert registered.status_code == 201

    old_session = web_app.app.test_client()
    old_csrf = old_session.get("/api/auth/csrf").get_json()["csrf_token"]
    logged_in = old_session.post("/api/auth/login", json={
        "email": email, "password": old_password
    }, headers={"X-CSRF-Token": old_csrf})
    assert logged_in.status_code == 200

    sent = {}
    def capture_email(user, raw_token):
        assert user.email == email
        sent["token"] = raw_token
        return True
    monkeypatch.setattr(web_app, "_send_password_reset_email", capture_email)

    csrf = client.get("/api/auth/csrf").get_json()["csrf_token"]
    requested = client.post("/api/auth/password-reset/request", json={"email": email},
                            headers={"X-CSRF-Token": csrf})
    assert requested.status_code == 200
    unknown = client.post("/api/auth/password-reset/request", json={
        "email": f"missing-{uuid.uuid4().hex}@example.com"
    }, headers={"X-CSRF-Token": csrf})
    assert unknown.status_code == 200
    assert unknown.get_json() == requested.get_json()
    assert sent["token"]

    with web_app.app.app_context():
        record = web_app.PasswordResetToken.query.order_by(
            web_app.PasswordResetToken.id.desc()
        ).first()
        assert record is not None
        assert record.token_hash != sent["token"]
        assert len(record.token_hash) == 64
        assert record.expires_at > datetime.now(timezone.utc).replace(tzinfo=None)

    completed = client.post("/api/auth/password-reset/complete", json={
        "token": sent["token"], "new_password": new_password
    }, headers={"X-CSRF-Token": csrf})
    assert completed.status_code == 200
    assert client.get("/api/auth/me").get_json()["user"] is None
    assert old_session.get("/api/auth/me").get_json()["user"] is None

    fresh_csrf = old_session.get("/api/auth/csrf").get_json()["csrf_token"]
    new_login = old_session.post("/api/auth/login", json={
        "email": email, "password": new_password
    }, headers={"X-CSRF-Token": fresh_csrf})
    assert new_login.status_code == 200

    replay_csrf = new_login.get_json()["csrf_token"]
    replay = old_session.post("/api/auth/password-reset/complete", json={
        "token": sent["token"], "new_password": "AnotherStrong789!"
    }, headers={"X-CSRF-Token": replay_csrf})
    assert replay.status_code == 400

    with web_app.app.app_context():
        user = web_app.User.query.filter_by(email=email).first()
        assert check_password_hash(user.password_hash, new_password)


def test_password_reset_rejects_missing_csrf_weak_password_and_expired_token():
    import uuid
    from datetime import datetime, timezone, timedelta
    import hashlib

    email = f"expired-reset-{uuid.uuid4().hex}@example.com"
    client = web_app.app.test_client()
    csrf = client.get("/api/auth/csrf").get_json()["csrf_token"]
    registered = client.post("/api/auth/register", json={
        "email": email, "password": "OldStrongPass123!"
    }, headers={"X-CSRF-Token": csrf})
    assert registered.status_code == 201
    csrf = registered.get_json()["csrf_token"]

    no_csrf = client.post("/api/auth/password-reset/request", json={"email": email})
    assert no_csrf.status_code == 400

    weak = client.post("/api/auth/password-reset/complete", json={
        "token": "arbitrary-token", "new_password": "short"
    }, headers={"X-CSRF-Token": csrf})
    assert weak.status_code == 400
    assert "10 and 128" in weak.get_json()["error"]

    raw_token = "expired-token-for-test"
    with web_app.app.app_context():
        user = web_app.User.query.filter_by(email=email).first()
        expired = web_app.PasswordResetToken(
            user_id=user.id,
            token_hash=hashlib.sha256(raw_token.encode("utf-8")).hexdigest(),
            request_fingerprint="a" * 64,
            created_at=datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=2),
            expires_at=datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=1),
        )
        web_app.db.session.add(expired)
        web_app.db.session.commit()

    expired_response = client.post("/api/auth/password-reset/complete", json={
        "token": raw_token, "new_password": "NewStrongPass456!"
    }, headers={"X-CSRF-Token": csrf})
    assert expired_response.status_code == 400
    assert "invalid or expired" in expired_response.get_json()["error"]


def test_password_reset_rate_limit_counts_failed_email_deliveries(monkeypatch):
    import uuid
    from datetime import datetime, timedelta, timezone

    email = f"reset-throttle-{uuid.uuid4().hex}@example.com"
    client = web_app.app.test_client()
    csrf = client.get("/api/auth/csrf").get_json()["csrf_token"]
    registered = client.post("/api/auth/register", json={
        "email": email, "password": "StrongPassword123!"
    }, headers={"X-CSRF-Token": csrf})
    assert registered.status_code == 201
    csrf = registered.get_json()["csrf_token"]

    with web_app.app.app_context():
        user = web_app.User.query.filter_by(email=email).first()
        prior = web_app.PasswordResetToken(
            user_id=user.id, token_hash="a" * 64,
            request_fingerprint="b" * 64,
            created_at=datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=2),
            expires_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=28),
        )
        web_app.db.session.add(prior)
        web_app.db.session.commit()
        prior_id = prior.id

    attempts = {"sent": 0}
    def failed_delivery(user, raw_token):
        attempts["sent"] += 1
        return False
    monkeypatch.setattr(web_app, "_send_password_reset_email", failed_delivery)

    responses = []
    for _ in range(4):
        response = client.post("/api/auth/password-reset/request", json={"email": email},
                               headers={"X-CSRF-Token": csrf})
        responses.append(response.status_code)
    assert responses == [200, 200, 200, 200]
    assert attempts["sent"] == 3

    with web_app.app.app_context():
        user = web_app.User.query.filter_by(email=email).first()
        records = web_app.PasswordResetToken.query.filter_by(user_id=user.id).all()
        assert len(records) == 4
        assert all(len(record.token_hash) == 64 for record in records)
        prior = web_app.db.session.get(web_app.PasswordResetToken, prior_id)
        assert prior.used_at is None


def test_security_headers_and_sensitive_api_cache_policy():
    client = web_app.app.test_client()
    page = client.get("/")
    assert page.status_code == 200
    assert page.headers["X-Content-Type-Options"] == "nosniff"
    assert page.headers["X-Frame-Options"] == "DENY"
    assert page.headers["Referrer-Policy"] == "no-referrer"
    reset_page = client.get("/?reset_token=sample-token")
    assert reset_page.headers["Cache-Control"] == "no-store"
    assert reset_page.headers["Pragma"] == "no-cache"
    assert page.headers["Permissions-Policy"] == "camera=(), microphone=(), geolocation=()"

    auth = client.get("/api/auth/me")
    assert auth.headers["Cache-Control"] == "no-store"
    assert auth.headers["Pragma"] == "no-cache"


def test_divisional_endpoint_returns_d7_d10_and_focused_analysis(monkeypatch):
    planets = {
        name: {"longitude": longitude, "retrograde": False}
        for name, longitude in {
            "Sun": 15.0, "Moon": 42.0, "Mars": 73.0, "Mercury": 104.0,
            "Jupiter": 135.0, "Venus": 166.0, "Saturn": 197.0,
            "Rahu": 228.0, "Ketu": 48.0,
        }.items()
    }
    natal = {
        "ascendant": {"longitude": 10.0},
        "planets": planets,
    }
    monkeypatch.setattr(web_app, "calculate_chart", lambda **kwargs: natal)
    response = web_app.app.test_client().post(
        "/api/kundli/divisional",
        json={
            "birth_datetime": "2001-08-14T05:30:00+05:30",
            "latitude": 19.076,
            "longitude": 72.8777,
        },
    )
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["d7_saptamsha"]["chart"]["division"] == "D7"
    assert payload["d10_dashamsha"]["chart"]["division"] == "D10"
    assert len(payload["d7_saptamsha"]["analysis"]["focus_houses"]) == 4
    assert len(payload["d10_dashamsha"]["analysis"]["focus_houses"]) == 5
    assert payload["d10_dashamsha"]["analysis"]["tenth_house"]["house"] == 10
    assert "not certain predictions" in payload["interpretation_note"]



def test_additional_vargas_endpoint_returns_d2_d3_d12_and_analysis(monkeypatch):
    planets = {
        name: {"longitude": longitude, "retrograde": False}
        for name, longitude in {
            "Sun": 15.0, "Moon": 42.0, "Mars": 73.0, "Mercury": 104.0,
            "Jupiter": 135.0, "Venus": 166.0, "Saturn": 197.0,
            "Rahu": 228.0, "Ketu": 48.0,
        }.items()
    }
    natal = {"ascendant": {"longitude": 10.0}, "planets": planets}
    monkeypatch.setattr(web_app, "calculate_chart", lambda **kwargs: natal)
    response = web_app.app.test_client().post(
        "/api/kundli/vargas",
        json={
            "birth_datetime": "2001-08-14T05:30:00+05:30",
            "latitude": 19.076,
            "longitude": 72.8777,
        },
    )
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["vargas"]["d2_hora"]["chart"]["division"] == "D2"
    assert payload["vargas"]["d3_drekkana"]["chart"]["division"] == "D3"
    assert payload["vargas"]["d12_dwadashamsha"]["chart"]["division"] == "D12"
    assert len(payload["vargas"]["d2_hora"]["analysis"]["focus_houses"]) == 3
    assert len(payload["vargas"]["d3_drekkana"]["analysis"]["focus_houses"]) == 3
    assert len(payload["vargas"]["d12_dwadashamsha"]["analysis"]["focus_houses"]) == 4
    assert "not certain predictions" in payload["interpretation_note"]


def test_additional_vargas_endpoint_rejects_missing_birth_fields():
    response = web_app.app.test_client().post(
        "/api/kundli/vargas",
        json={"birth_datetime": "2001-08-14T05:30:00+05:30"},
    )
    assert response.status_code == 400
    assert set(response.get_json()["missing_fields"]) == {"latitude", "longitude"}


def test_additional_vargas_endpoint_rejects_non_json_payload():
    response = web_app.app.test_client().post(
        "/api/kundli/vargas",
        data="not-json",
        content_type="text/plain",
    )
    assert response.status_code == 400

def test_divisional_endpoint_rejects_missing_birth_fields():
    response = web_app.app.test_client().post(
        "/api/kundli/divisional",
        json={"birth_datetime": "2001-08-14T05:30:00+05:30"},
    )
    assert response.status_code == 400
    assert set(response.get_json()["missing_fields"]) == {"latitude", "longitude"}


def test_divisional_endpoint_rejects_non_json_payload():
    response = web_app.app.test_client().post(
        "/api/kundli/divisional",
        data="not-json",
        content_type="text/plain",
    )
    assert response.status_code == 400


def test_kundli_dashboard_includes_d7_d10_tabs_and_report_request():
    html = web_app.app.test_client().get("/").get_data(as_text=True)
    assert "Advanced Varga Charts" in html
    assert "D7 · Saptamsha" in html
    assert "D10 · Dashamsha" in html
    assert 'fetch("/api/kundli/divisional"' in html
    assert "D7 और D10 गणना सफल" in html
    assert "More Varga Charts" in html
    assert "D2, D3 और D12 गणना सफल" in html
    assert 'fetch("/api/kundli/vargas"' in html
    assert "Astrology Data Analytics Lab" in html
    assert "Mean · औसत" in html
    assert "Median · मध्यिका" in html
    assert "Mode · बहुलक" in html
    assert "House Occupancy · Pie / Probability Distribution" in html
    assert "House × Graha · Matrix Table" in html
    assert "Ashtakavarga Graphical Analysis · अष्टकवर्ग" in html
    assert "Sarvashtakavarga · 12-house Bindu Bar Chart" in html
    assert "Bhinna Ashtakavarga · Graha × House Heatmap" in html
    assert "Heatmap रंग केवल तुलनात्मक bindu intensity" in html
    assert "Shadbala Component Dashboard · ग्रह बल" in html
    assert "Uchcha Bala" in html
    assert "Dig Bala · geometric" in html
    assert "Paksha Bala · phase estimate" in html
    assert "Naisargika Bala" in html
    assert "पूर्ण शास्त्रीय षड्बल नहीं है" in html
    assert "Bhava Bala Indicators · भाव विश्लेषण" in html
    assert "SAV bindus:" in html
    assert "Aspected by:" in html
    assert "Calculation Flowchart" in html
    assert "API Connector Matrix" in html
    assert "not empirical life-outcome probabilities" in html
    assert "Astro + Science + Space Design Studio" in html
    assert "AP · HP · GP Pattern Analysis" in html
    assert "Vimshottari Mahadasha · AP/HP/GP Duration Pattern" in html
    assert "Newtonian Gravitation · वास्तविक ephemeris distance" in html
    assert "Trigonometry · Logarithm · Logistic — Live Kundli Metrics" in html
    assert "Trigonometric Angular Separation" in html
    assert "Logistic Transform · Planetary Motion Index" in html
    assert "Logarithmic Scale · Gravitational Force" in html
    assert "AP · HP · GP Progression Lab" not in html
    assert "Newton's Laws of Motion" not in html
    assert "Calculate gravitational force" not in html
    assert "Tarot · Daily Reflection Card" in html
    assert "Past · Present · Future" in html
    assert "तीनों कार्ड अलग-अलग चुने गए हैं" in html
    assert "Horoscope · Birth-chart Reflection" in html
    assert "Planetary placement snapshot · ग्रह स्थिति" in html
    assert "Graha Drishti Matrix · ग्रह दृष्टि" in html
    assert "पराशरी ग्रह-दृष्टि" in html
    assert "यहाँ ग्रहों की राशि, भाव और retrograde स्थिति दिखाई गई है" in html
    assert "Vastu + Feng Shui · Room & Direction Guide" in html
    assert "Image Generation Studio" in html
    assert 'fetch("/generate-image",{method:"POST"' in html
    assert 'fetch("/horoscope?sign="' in html



def test_astrological_science_metrics_use_ephemeris_units_and_trigonometry():
    from astro_science_engine import calculate_astrological_science_metrics

    planets = {
        "Sun": {"longitude": 0.0, "longitude_speed_deg_day": 1.0, "distance_au": 1.0},
        "Moon": {"longitude": 90.0, "longitude_speed_deg_day": -0.5, "distance_au": 0.00257},
        "Rahu": {"longitude": 180.0, "longitude_speed_deg_day": -0.05},
        "Ketu": {"longitude": 270.0, "longitude_speed_deg_day": -0.05},
    }
    dasha = {"mahadasha_periods": [
        {"duration_years": 6}, {"duration_years": 10}, {"duration_years": 7}
    ]}

    result = calculate_astrological_science_metrics(planets, dasha)
    motion = {item["name"]: item for item in result["planetary_motion"]}

    assert motion["Sun"]["speed_rad_second"] == pytest.approx(
        1.0 * math.pi / 180.0 / 86400.0, abs=1e-14
    )
    assert motion["Moon"]["retrograde"] is True
    assert motion["Sun"]["trig_cos"] == pytest.approx(1.0)
    assert motion["Sun"]["trig_sin"] == pytest.approx(0.0, abs=1e-10)
    assert motion["Moon"]["trig_sin"] == pytest.approx(1.0)
    assert len(result["angular_separations"]) == 6
    pairs = {
        frozenset((item["first"], item["second"])): item["separation_deg"]
        for item in result["angular_separations"]
    }
    assert pairs[frozenset(("Sun", "Moon"))] == pytest.approx(90.0)
    assert pairs[frozenset(("Sun", "Rahu"))] == pytest.approx(180.0)
    assert sum(result["angular_gap_progressions"]["terms"]) == pytest.approx(360.0)
    assert result["vimshottari_duration_progressions"]["ap"]["differences"] == [4.0, -3.0]


def test_astrological_science_gravity_uses_newton_inverse_square_formula():
    from astro_science_engine import (
        AU_METRES, BODY_MASSES_KG, EARTH_MASS_KG, G,
        calculate_astrological_science_metrics,
    )

    planets = {
        "Sun": {"longitude": 12.0, "longitude_speed_deg_day": 0.0, "distance_au": 1.0},
        "Rahu": {"longitude": 192.0, "longitude_speed_deg_day": -0.1},
        "Ketu": {"longitude": 12.0, "longitude_speed_deg_day": -0.1},
    }
    result = calculate_astrological_science_metrics(planets, {"mahadasha_periods": []})
    gravity = result["newtonian_gravity"]["earth_body_interactions"]

    assert len(gravity) == 1
    sun = gravity[0]
    distance_m = AU_METRES
    expected_acceleration = G * BODY_MASSES_KG["Sun"] / distance_m**2
    expected_force = EARTH_MASS_KG * expected_acceleration
    assert sun["acceleration_at_earth_m_s2"] == pytest.approx(expected_acceleration)
    assert sun["earth_body_force_newton"] == pytest.approx(expected_force)
    assert sun["log10_force_newton"] == pytest.approx(math.log10(expected_force))
    assert result["laws_mapping"]["second_law"].startswith("F = ma")


def test_astrological_science_metrics_reject_non_finite_ephemeris_inputs():
    from astro_science_engine import calculate_astrological_science_metrics

    with pytest.raises(ValueError, match="longitude must be finite"):
        calculate_astrological_science_metrics(
            {"Sun": {"longitude": float("nan")}}, {"mahadasha_periods": []}
        )
    with pytest.raises(ValueError, match="angular speed must be finite"):
        calculate_astrological_science_metrics(
            {"Sun": {"longitude": 0.0, "longitude_speed_deg_day": float("inf")}},
            {"mahadasha_periods": []},
        )


def test_homepage_uses_responsive_kundli_workspace_navigation():
    response = web_app.app.test_client().get("/")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert 'class="km-topbar"' in html
    assert 'href="#kundliForm"' in html
    assert 'href="#accountPanel"' in html
    assert 'aria-label="Main navigation"' in html
    assert "grid-template-columns:repeat(2,minmax(0,1fr))" in html
    assert "@media(max-width:760px)" in html
    assert "grid-template-columns:1fr!important" in html
    assert 'id="kundliForm"' in html
    assert 'id="savedKundlis"' in html


def test_homepage_explains_three_step_kundli_creation_flow():
    response = web_app.app.test_client().get("/")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert 'aria-label="Kundli creation steps"' in html
    assert 'class="km-step is-current"' in html
    assert "Birth details" in html
    assert "Search and confirm" in html
    assert "Review your chart" in html
    assert ".km-stepper{display:grid;grid-template-columns:repeat(3,minmax(0,1fr))" in html


def test_kundli_results_include_sticky_section_navigation():
    response = web_app.app.test_client().get("/")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert 'aria-label", "Kundli report sections"' in html
    assert 'className = "km-result-nav"' in html
    assert '["Overview","km-chart-overview"]' in html
    assert '["Analytics","km-chart-analytics"]' in html
    assert '["Science","km-chart-science"]' in html
    assert '["D7 / D10","km-chart-divisional"]' in html
    assert 'position:sticky' in html
    assert 'scroll-margin-top:78px' in html


def test_chart_dashboard_has_accessible_house_grid_and_planet_tables():
    response = web_app.app.test_client().get("/")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert 'chartGrid.setAttribute("role","group")' in html
    assert 'aria-label","12-house Vedic chart"' in html
    assert 'table.setAttribute("aria-label",isD1?' in html
    assert 'caption.className="km-table-caption"' in html
    assert 'th.scope="col"' in html
    assert ".km-table-caption{text-align:left" in html
    assert ".km-dashboard .km-house{display:flex" in html



def test_kundli_results_tables_scroll_with_sticky_headers_on_small_screens():
    response = web_app.app.test_client().get("/")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert ".km-table-wrap{max-height:min(58vh,520px);overflow:auto;overscroll-behavior:contain" in html
    assert "-webkit-overflow-scrolling:touch" in html
    assert "@media(max-width:380px){.km-dashboard .km-chart-grid{grid-template-columns:1fr}" in html
    assert ".km-table thead th{position:sticky;top:0;z-index:1}" in html


def test_homepage_has_mobile_viewport_and_safe_svg_title_creation():
    response = web_app.app.test_client().get("/")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">' in html
    assert 'const arcTitle=document.createElementNS(svgNS,"title");arcTitle.textContent=' in html
    assert 'arc.append(arcTitle);dashaCycleSvg.append(arc);' in html
    assert 'arc.append(document.createElementNS(svgNS,"title")).textContent=' not in html


def test_workspace_has_mobile_overflow_and_small_screen_layout_guards():
    response = web_app.app.test_client().get("/")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "html,body{width:100%;max-width:100%;overflow-x:hidden}" in html
    assert "@media(max-width:900px)" in html
    assert "@media(max-width:760px)" in html
    assert "@media(max-width:420px)" in html
    assert ".km-dashboard table{max-width:100%;display:block;overflow-x:auto" in html
