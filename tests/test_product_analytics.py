import product_analytics


class FakePostHog:
    def __init__(self):
        self.events = []

    def capture(self, **kwargs):
        self.events.append(kwargs)


def test_capture_event_uses_pseudonymous_authenticated_id(monkeypatch):
    fake = FakePostHog()
    monkeypatch.setattr(product_analytics, "_client", fake)

    from app import app
    with app.test_request_context("/api/kundli/d1"):
        from flask import session
        session["user_id"] = 73
        product_analytics.capture_event(
            "kundli_chart_generated", {"chart_type": "D1"}
        )

    assert len(fake.events) == 1
    assert fake.events[0]["distinct_id"] == "user:73"
    assert fake.events[0]["event"] == "kundli_chart_generated"
    assert fake.events[0]["properties"] == {"chart_type": "D1"}


def test_capture_event_uses_stable_anonymous_id(monkeypatch):
    fake = FakePostHog()
    monkeypatch.setattr(product_analytics, "_client", fake)

    from app import app
    with app.test_request_context("/"):
        from flask import session
        product_analytics.capture_event("app_opened", {"entry_point": "homepage"})
        first_id = session["analytics_distinct_id"]
        product_analytics.capture_event("app_opened", {"entry_point": "homepage"})

    assert fake.events[0]["distinct_id"] == f"anon:{first_id}"
    assert fake.events[1]["distinct_id"] == f"anon:{first_id}"


def test_capture_event_is_noop_when_posthog_is_not_configured(monkeypatch):
    monkeypatch.setattr(product_analytics, "_client", None)
    from app import app
    with app.test_request_context("/"):
        product_analytics.capture_event("app_opened", {"entry_point": "homepage"})
