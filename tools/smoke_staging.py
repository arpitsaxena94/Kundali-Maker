"""Live staging smoke test for registration, chart, PDF and saved-Kundli persistence.

Creates one uniquely named synthetic test account and one synthetic saved chart.
The account and chart are intentionally retained in the staging database as a
durable persistence check. Never point this script at production.
"""
from __future__ import annotations

import json
import os
import secrets
import sys
import time
import uuid

import requests


BASE_URL = os.environ.get(
    "STAGING_BASE_URL", "https://kundli-maker-staging.onrender.com"
).rstrip("/")
REFERENCE = {
    "birth_datetime": "2001-08-14T05:30:00+05:30",
    "latitude": 19.0760,
    "longitude": 72.8777,
    "birth_place": "Mumbai (synthetic test)",
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def main() -> int:
    require("kundli-maker-staging" in BASE_URL, "Refusing to run unless target is the staging host.")
    session = requests.Session()
    session.headers.update({"User-Agent": "KundaliMaker-StagingPersistenceCheck/1.0"})
    timings = {}

    started = time.perf_counter()
    home = session.get(BASE_URL + "/", timeout=180)
    timings["home_seconds"] = round(time.perf_counter() - started, 4)
    require(home.status_code == 200, f"Staging homepage returned HTTP {home.status_code}")

    started = time.perf_counter()
    csrf_response = session.get(BASE_URL + "/api/auth/csrf", timeout=60)
    require(csrf_response.status_code == 200, "Could not obtain initial CSRF token")
    csrf = csrf_response.json()["csrf_token"]

    test_tag = uuid.uuid4().hex
    email = f"staging-check-{test_tag}@example.test"
    password = secrets.token_urlsafe(24)
    register = session.post(
        BASE_URL + "/api/auth/register",
        json={
            "email": email,
            "password": password,
            "display_name": "Staging Persistence Check",
        },
        headers={"X-CSRF-Token": csrf},
        timeout=60,
    )
    require(register.status_code == 201, f"Synthetic account registration returned HTTP {register.status_code}")
    account = register.json()
    user_id = account["user"]["id"]
    csrf = account["csrf_token"]
    timings["register_seconds"] = round(time.perf_counter() - started, 4)

    started = time.perf_counter()
    chart_response = session.post(
        BASE_URL + "/api/kundli/d1",
        json={key: REFERENCE[key] for key in ("birth_datetime", "latitude", "longitude")},
        timeout=180,
    )
    require(chart_response.status_code == 200, f"D1 chart API returned HTTP {chart_response.status_code}")
    chart = chart_response.json()
    require(isinstance(chart.get("planets"), dict) and bool(chart["planets"]), "Chart response has no planetary placements")
    require(isinstance(chart.get("ascendant"), dict), "Chart response has no ascendant")
    timings["chart_api_seconds"] = round(time.perf_counter() - started, 4)

    started = time.perf_counter()
    pdf_response = session.post(
        BASE_URL + "/api/kundli/report.pdf",
        json={
            **REFERENCE,
            "name": "Staging Persistence Check",
        },
        timeout=180,
    )
    require(pdf_response.status_code == 200, f"PDF endpoint returned HTTP {pdf_response.status_code}")
    require(pdf_response.content.startswith(b"%PDF"), "PDF endpoint did not return a valid PDF signature")
    timings["pdf_seconds"] = round(time.perf_counter() - started, 4)

    title = f"STAGING PERSISTENCE CHECK {test_tag[:12]}"
    started = time.perf_counter()
    saved_response = session.post(
        BASE_URL + "/api/kundlis",
        json={
            "title": title,
            "birth_datetime": REFERENCE["birth_datetime"],
            "birth_place": REFERENCE["birth_place"],
            "latitude": REFERENCE["latitude"],
            "longitude": REFERENCE["longitude"],
            "chart": chart,
        },
        headers={"X-CSRF-Token": csrf},
        timeout=120,
    )
    require(saved_response.status_code == 201, f"Save Kundli returned HTTP {saved_response.status_code}")
    saved_id = saved_response.json()["id"]
    timings["save_seconds"] = round(time.perf_counter() - started, 4)

    started = time.perf_counter()
    listing = session.get(BASE_URL + "/api/kundlis", timeout=60)
    require(listing.status_code == 200, f"Saved Kundli list returned HTTP {listing.status_code}")
    listed = next((item for item in listing.json().get("kundlis", []) if item.get("id") == saved_id), None)
    require(listed is not None, "Newly saved Kundli was not present in the account list")
    timings["list_read_seconds"] = round(time.perf_counter() - started, 4)

    started = time.perf_counter()
    detail = session.get(BASE_URL + f"/api/kundlis/{saved_id}", timeout=60)
    require(detail.status_code == 200, f"Saved Kundli detail returned HTTP {detail.status_code}")
    stored = detail.json()
    require(stored.get("title") == title, "Saved Kundli title did not round-trip")
    require(stored.get("chart", {}).get("ascendant") == chart.get("ascendant"), "Saved chart data did not round-trip")
    require(stored.get("birth_datetime") == REFERENCE["birth_datetime"], "Birth datetime did not round-trip")
    timings["detail_read_seconds"] = round(time.perf_counter() - started, 4)

    me = session.get(BASE_URL + "/api/auth/me", timeout=60)
    require(me.status_code == 200 and me.json().get("user", {}).get("id") == user_id, "Authenticated session did not persist")

    result = {
        "status": "passed",
        "target": BASE_URL,
        "test_user_id": user_id,
        "saved_kundli_id": saved_id,
        "saved_title": title,
        "checks": {
            "homepage": "passed",
            "csrf_and_registration": "passed",
            "d1_chart_api": "passed",
            "pdf_generation": "passed",
            "save_to_postgres_via_api": "passed",
            "list_readback": "passed",
            "detail_and_chart_json_readback": "passed",
            "authenticated_session": "passed",
        },
        "timings_seconds": timings,
        "retained_test_data": True,
        "note": "Synthetic test account and chart are retained in staging for direct Neon verification. No production endpoint is targeted.",
    }
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(json.dumps({"status": "failed", "error": str(exc), "target": BASE_URL}, indent=2))
        raise
