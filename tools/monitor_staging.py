"""Periodic staging uptime and database-readiness check.

The monitor intentionally uses only non-mutating endpoints and does not submit
birth details, create accounts, or access saved-user records.
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests


BASE_URL = os.environ.get(
    "STAGING_BASE_URL", "https://kundli-maker-staging.onrender.com"
).rstrip("/")
REPORT = Path("monitoring-report.json")


def main() -> int:
    if "kundli-maker-staging" not in BASE_URL:
        raise RuntimeError("Refusing to monitor a non-staging host.")

    session = requests.Session()
    session.headers.update({"User-Agent": "KundaliMaker-StagingMonitor/1.0"})
    checks = []
    failures = []

    # A push-triggered monitor can start a few seconds before Render finishes
    # deploying that same commit. Retry the health endpoint while the previous
    # version is still serving its legacy payload, up to five minutes.
    health_started = time.perf_counter()
    health_item = None
    for attempt in range(20):
        try:
            response = session.get(BASE_URL + "/healthz", timeout=60)
            payload = response.json() if response.headers.get("content-type", "").startswith("application/json") else {}
            health_item = {
                "path": "/healthz",
                "status_code": response.status_code,
                "elapsed_seconds": round(time.perf_counter() - health_started, 4),
                "database_ready": payload.get("database") == "ok",
                "deployment_wait_attempts": attempt + 1,
            }
            if response.status_code == 200 and payload.get("status") == "ok" and payload.get("database") == "ok":
                break
            if response.status_code not in (200, 503):
                health_item["error"] = f"Unexpected HTTP {response.status_code}"
                break
        except requests.RequestException as exc:
            health_item = {
                "path": "/healthz",
                "elapsed_seconds": round(time.perf_counter() - health_started, 4),
                "error_type": type(exc).__name__,
                "deployment_wait_attempts": attempt + 1,
            }
        if attempt < 19:
            time.sleep(15)
    checks.append(health_item or {"path": "/healthz", "error": "No health response"})
    if not health_item or health_item.get("status_code") != 200 or not health_item.get("database_ready"):
        failures.append("/healthz: web or database readiness check failed")

    for path, expected_status in (
        ("/api/auth/csrf", 200),
        ("/", 200),
    ):
        started = time.perf_counter()
        try:
            response = session.get(BASE_URL + path, timeout=180 if path == "/" else 60)
            elapsed = round(time.perf_counter() - started, 4)
            item = {
                "path": path,
                "status_code": response.status_code,
                "elapsed_seconds": elapsed,
            }
            if response.status_code != expected_status:
                item["error"] = f"Expected HTTP {expected_status}"
                failures.append(path + ": unexpected HTTP status")
            elif path == "/api/auth/csrf":
                if not response.json().get("csrf_token"):
                    item["error"] = "CSRF endpoint returned no token"
                    failures.append(path + ": CSRF token missing")
            checks.append(item)
        except requests.RequestException as exc:
            elapsed = round(time.perf_counter() - started, 4)
            checks.append({
                "path": path,
                "elapsed_seconds": elapsed,
                "error_type": type(exc).__name__,
            })
            failures.append(path + ": request failed (" + type(exc).__name__ + ")")

    # Invalid empty payload must be rejected by validation, not a server error.
    started = time.perf_counter()
    try:
        response = session.post(BASE_URL + "/api/kundli/d1", json={}, timeout=60)
        elapsed = round(time.perf_counter() - started, 4)
        valid_rejection = response.status_code == 400
        checks.append({
            "path": "/api/kundli/d1 (validation probe)",
            "status_code": response.status_code,
            "elapsed_seconds": elapsed,
            "expected_validation_response": valid_rejection,
        })
        if not valid_rejection:
            failures.append("/api/kundli/d1: validation probe did not return HTTP 400")
    except requests.RequestException as exc:
        checks.append({
            "path": "/api/kundli/d1 (validation probe)",
            "error_type": type(exc).__name__,
        })
        failures.append("/api/kundli/d1: validation probe request failed")

    result = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "target": BASE_URL,
        "status": "failed" if failures else "passed",
        "checks": checks,
        "failures": failures,
    }
    REPORT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
