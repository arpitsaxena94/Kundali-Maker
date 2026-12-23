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
