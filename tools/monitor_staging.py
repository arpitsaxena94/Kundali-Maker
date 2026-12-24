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

    for path, expected_status in (
        ("/healthz", 200),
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
            elif path == "/healthz":
                payload = response.json()
                item["database_ready"] = payload.get("database") == "ok"
                if payload.get("status") != "ok" or payload.get("database") != "ok":
                    item["error"] = "Web or database readiness check failed"
                    failures.append(path + ": readiness payload not healthy")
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
