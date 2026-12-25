"""Per-user, encrypted read-only analytics integrations for Kundali Maker."""
import json
import os
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import requests
from cryptography.fernet import Fernet, InvalidToken
from flask import Blueprint, jsonify, request, session
from account_store import db, User

integrations_bp = Blueprint("integrations", __name__, url_prefix="/api/integrations")
PROVIDERS = {"linear", "stripe", "posthog"}
DEFAULT_POSTHOG_HOST = "https://us.posthog.com"


class IntegrationCredential(db.Model):
    __tablename__ = "integration_credentials"
    __table_args__ = (db.UniqueConstraint("user_id", "provider", name="uq_integration_user_provider"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    provider = db.Column(db.String(24), nullable=False)
    encrypted_config = db.Column(db.Text, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))


def _user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    try:
        return db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None


def _csrf_ok():
    supplied = request.headers.get("X-CSRF-Token", "")
    expected = session.get("csrf_token", "")
    return bool(supplied and expected and supplied == expected)


def _fernet():
    key = os.environ.get("INTEGRATIONS_ENCRYPTION_KEY", "").strip()
    if not key:
        raise RuntimeError("Integration encryption is not configured on the server.")
    return Fernet(key.encode("ascii"))


def _encrypt(config):
    return _fernet().encrypt(json.dumps(config, separators=(",", ":")).encode()).decode("ascii")


def _decrypt(row):
    try:
        return json.loads(_fernet().decrypt(row.encrypted_config.encode("ascii")).decode("utf-8"))
    except (InvalidToken, ValueError, TypeError):
        raise RuntimeError("Stored integration credentials could not be decrypted.")


def _credential(user_id, provider):
    return IntegrationCredential.query.filter_by(user_id=user_id, provider=provider).first()


@integrations_bp.get("/status")
def integration_status():
    user = _user()
    if not user:
        return jsonify({"error": "Please login to manage integrations."}), 401
    rows = IntegrationCredential.query.filter_by(user_id=user.id).all()
    connected = {row.provider for row in rows}
    return jsonify({"providers": {name: {"connected": name in connected} for name in sorted(PROVIDERS)}})


@integrations_bp.post("/credentials")
def save_integration():
    user = _user()
    if not user:
        return jsonify({"error": "Please login to manage integrations."}), 401
    if not _csrf_ok():
        return jsonify({"error": "Your session security token expired. Refresh the page and try again."}), 400
    data = request.get_json(silent=True) or {}
    provider = str(data.get("provider", "")).strip().lower()
    if provider not in PROVIDERS:
        return jsonify({"error": "Choose Linear, Stripe or PostHog."}), 400

    if provider in {"linear", "stripe"}:
        api_key = str(data.get("api_key", "")).strip()
        if not api_key or len(api_key) > 4096:
            return jsonify({"error": "Enter a valid API key."}), 400
        config = {"api_key": api_key}
    else:
        api_key = str(data.get("api_key", "")).strip()
        project_id = str(data.get("project_id", "")).strip()
        host = str(data.get("host") or DEFAULT_POSTHOG_HOST).strip().rstrip("/")
        if not api_key or len(api_key) > 4096 or not project_id or len(project_id) > 64:
            return jsonify({"error": "PostHog API key and project ID are required."}), 400
        if not host.startswith(("https://", "http://")) or len(host) > 300:
            return jsonify({"error": "Enter a valid PostHog host URL."}), 400
        config = {"api_key": api_key, "project_id": project_id, "host": host}

    try:
        encrypted = _encrypt(config)
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 503
    row = _credential(user.id, provider)
    if row is None:
        row = IntegrationCredential(user_id=user.id, provider=provider, encrypted_config=encrypted)
        db.session.add(row)
    else:
        row.encrypted_config = encrypted
        row.updated_at = datetime.now(timezone.utc)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"error": "Could not save integration settings."}), 500
    return jsonify({"ok": True, "provider": provider, "connected": True})


@integrations_bp.delete("/credentials/<provider>")
def remove_integration(provider):
    user = _user()
    if not user:
        return jsonify({"error": "Please login to manage integrations."}), 401
    if not _csrf_ok():
        return jsonify({"error": "Your session security token expired. Refresh the page and try again."}), 400
    provider = str(provider).strip().lower()
    if provider not in PROVIDERS:
        return jsonify({"error": "Unknown integration."}), 404
    row = _credential(user.id, provider)
    if row:
        db.session.delete(row)
        db.session.commit()
    return jsonify({"ok": True, "provider": provider, "connected": False})


def _linear(config):
    query = """query KundaliMakerAnalytics {
      viewer { name }
      issues(first: 100, orderBy: updatedAt) {
        nodes { createdAt updatedAt completedAt state { name type } }
      }
    }"""
    response = requests.post(
        "https://api.linear.app/graphql",
        headers={"Authorization": config["api_key"], "Content-Type": "application/json"},
        json={"query": query}, timeout=15,
    )
    if response.status_code >= 400:
        raise RuntimeError(f"Linear returned HTTP {response.status_code}; check the API key and read permissions.")
    payload = response.json()
    if payload.get("errors"):
        raise RuntimeError("Linear rejected the analytics query; check API key permissions.")
    data = payload.get("data") or {}
    issues = (data.get("issues") or {}).get("nodes") or []
    daily = defaultdict(int)
    completed = 0
    open_count = 0
    cutoff = datetime.now(timezone.utc) - timedelta(days=14)
    for issue in issues:
        state = issue.get("state") or {}
        if state.get("type") == "completed":
            completed += 1
        else:
            open_count += 1
        stamp = issue.get("updatedAt")
        if stamp:
            day = stamp[:10]
            try:
                if datetime.fromisoformat(stamp.replace("Z", "+00:00")) >= cutoff:
                    daily[day] += 1
            except ValueError:
                pass
    return {
        "account": (data.get("viewer") or {}).get("name") or "Connected workspace",
        "issues_sampled": len(issues), "open_issues": open_count,
        "completed_issues": completed, "daily": [{"date": k, "count": daily[k]} for k in sorted(daily)],
    }


def _stripe(config):
    counts = {"paid": 0, "failed": 0}
    totals = defaultdict(int)
    daily = defaultdict(int)
    params = {"limit": 100}
    for _ in range(5):
        response = requests.get(
            "https://api.stripe.com/v1/charges",
            auth=(config["api_key"], ""), params=params, timeout=15,
        )
        if response.status_code >= 400:
            raise RuntimeError(f"Stripe returned HTTP {response.status_code}; check the key and read permissions.")
        payload = response.json()
        rows = payload.get("data") or []
        for charge in rows:
            created = charge.get("created")
            currency = str(charge.get("currency") or "unknown").upper()
            if charge.get("paid") and not charge.get("refunded"):
                counts["paid"] += 1
                totals[currency] += int(charge.get("amount") or 0)
            elif charge.get("status") == "failed" or charge.get("failure_code"):
                counts["failed"] += 1
            if created:
                day = datetime.fromtimestamp(int(created), timezone.utc).date().isoformat()
                daily[day] += 1
        if not payload.get("has_more") or not rows:
            break
        params["starting_after"] = rows[-1]["id"]
    return {
        "paid_charges_sampled": counts["paid"], "failed_charges_sampled": counts["failed"],
        "gross_paid_by_currency": {key: round(value / 100, 2) for key, value in totals.items()},
        "daily": [{"date": k, "count": daily[k]} for k in sorted(daily)],
    }


def _posthog(config):
    host = config.get("host") or DEFAULT_POSTHOG_HOST
    query = """SELECT toDate(timestamp) AS date, count() AS pageviews,
      uniq(distinct_id) AS visitors
      FROM events
      WHERE event = '$pageview' AND timestamp >= now() - INTERVAL 14 DAY
      GROUP BY date ORDER BY date"""
    response = requests.post(
        f"{host}/api/projects/{config['project_id']}/query/",
        headers={"Authorization": f"Bearer {config['api_key']}"},
        json={"query": {"kind": "HogQLQuery", "query": query}}, timeout=20,
    )
    if response.status_code >= 400:
        raise RuntimeError(f"PostHog returned HTTP {response.status_code}; check host, project ID and query permissions.")
    payload = response.json()
    rows = payload.get("results") or []
    daily = []
    pageviews = visitors = 0
    for row in rows:
        if not isinstance(row, list) or len(row) < 3:
            continue
        count, unique = int(row[1] or 0), int(row[2] or 0)
        pageviews += count
        visitors += unique
        daily.append({"date": str(row[0])[:10], "pageviews": count, "visitors": unique})
    return {"project_id": config["project_id"], "pageviews_14d": pageviews,
            "unique_visitors_14d": visitors, "daily": daily}


@integrations_bp.get("/analytics")
def integration_analytics():
    user = _user()
    if not user:
        return jsonify({"error": "Please login to view platform analytics."}), 401
    output = {"window_days": 14, "providers": {}}
    for provider in sorted(PROVIDERS):
        row = _credential(user.id, provider)
        if not row:
            output["providers"][provider] = {"connected": False}
            continue
        try:
            config = _decrypt(row)
            if provider == "linear":
                metrics = _linear(config)
            elif provider == "stripe":
                metrics = _stripe(config)
            else:
                metrics = _posthog(config)
            output["providers"][provider] = {"connected": True, "ok": True, "metrics": metrics}
        except requests.Timeout:
            output["providers"][provider] = {"connected": True, "ok": False, "error": "Provider request timed out."}
        except requests.RequestException:
            output["providers"][provider] = {"connected": True, "ok": False, "error": "Could not reach provider API."}
        except Exception as exc:
            output["providers"][provider] = {"connected": True, "ok": False, "error": str(exc)[:240]}
    return jsonify(output)
