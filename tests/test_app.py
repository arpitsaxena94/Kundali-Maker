import base64

import requests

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


def test_image_generation_requires_configured_token(monkeypatch):
    monkeypatch.setattr(web_app, "HUGGING_FACE_TOKEN", None)
    response = web_app.app.test_client().get("/generate-image?prompt=sunrise")
    assert response.status_code == 503
    assert "not configured" in response.get_json()["error"]


def test_image_request_connection_error_is_handled_without_unbound_response(monkeypatch):
    monkeypatch.setattr(web_app, "HUGGING_FACE_TOKEN", "test-token")

    def connection_error(*args, **kwargs):
        raise requests.ConnectionError("network unavailable")

    monkeypatch.setattr(web_app.requests, "post", connection_error)
    response = web_app.app.test_client().get("/generate-image?prompt=sunrise")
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
    response = web_app.app.test_client().get("/generate-image?prompt=sunrise")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["content_type"] == "image/png"
    assert base64.b64decode(payload["image_data"]) == image_bytes


def test_image_generation_rejects_oversized_prompt(monkeypatch):
    monkeypatch.setattr(web_app, "HUGGING_FACE_TOKEN", "test-token")
    response = web_app.app.test_client().get("/generate-image?prompt=" + ("x" * 1001))
    assert response.status_code == 400


def test_healthz_returns_ready():
    response = web_app.app.test_client().get("/healthz")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_homepage_renders():
    response = web_app.app.test_client().get("/")
    assert response.status_code == 200
    assert b"Horoscope & Image Generator" in response.data
    assert b"Generate Vedic Kundli" in response.data
    assert b"kundliForm.addEventListener" in response.data
    assert b"/api/kundli/report.pdf" in response.data
    assert b"My Kundli Account" in response.data
    assert b"Save to My Kundlis" in response.data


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
    }
    monkeypatch.setattr(web_app, "calculate_chart", lambda **kwargs: chart)
    response = web_app.app.test_client().post("/api/kundli/report.pdf", json={
        "name": "Test", "birth_place": "Jhansi",
        "birth_datetime": "2000-01-01T05:30:00+05:30",
        "latitude": 25.4, "longitude": 78.5,
    })
    assert response.status_code == 200
    assert response.mimetype == "application/pdf"
    assert response.data.startswith(b"%PDF")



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
