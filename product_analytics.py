"""Privacy-conscious server-side PostHog events for Kundli Maker."""
import atexit
import logging
import os
import secrets

from flask import current_app, has_request_context, session
from posthog import Posthog

_client = None
_logger = logging.getLogger(__name__)


def init_analytics(app):
    """Initialize one PostHog client per worker; analytics is optional."""
    global _client
    token = os.environ.get("POSTHOG_PROJECT_TOKEN")
    host = os.environ.get("POSTHOG_HOST")
    if not token or not host:
        _client = None
        app.logger.info("PostHog analytics disabled: POSTHOG_PROJECT_TOKEN/POSTHOG_HOST not configured")
        return

    try:
        _client = Posthog(token, host=host, disable_geoip=True)
        app.extensions["posthog"] = _client
        atexit.register(_client.shutdown)
    except Exception:
        _client = None
        app.logger.exception("PostHog initialization failed; continuing without analytics")


def _distinct_id():
    if not has_request_context():
        return "system"
    user_id = session.get("user_id")
    if user_id is not None:
        return f"user:{user_id}"
    anonymous_id = session.get("analytics_distinct_id")
    if not anonymous_id:
        anonymous_id = secrets.token_urlsafe(18)
        session["analytics_distinct_id"] = anonymous_id
    return f"anon:{anonymous_id}"


def capture_event(event_name, properties=None):
    """Capture an allow-listed, non-PII event without affecting app requests."""
    if _client is None:
        return
    safe_properties = properties if isinstance(properties, dict) else {}
    try:
        _client.capture(
            distinct_id=_distinct_id(),
            event=event_name,
            properties=safe_properties,
        )
    except Exception:
        _logger.exception("PostHog event capture failed for event=%s", event_name)
