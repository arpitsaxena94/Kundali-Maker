#!/usr/bin/env python3
"""End-to-end smoke test for the KundliMaker staging account and saved-Kundli APIs.

Usage:
  python scripts/staging_smoke.py
  KUNDLIMAKER_BASE_URL=https://kundli-maker-staging.onrender.com python scripts/staging_smoke.py

Creates a uniquely named disposable account and a tiny synthetic chart, then
verifies register, logout, login, save, list, reopen, delete, and logout.
The test attempts cleanup if an intermediate step fails.
"""
import os
import sys
import uuid

import requests


BASE_URL = os.environ.get(
    "KUNDLIMAKER_BASE_URL", "https://kundli-maker-staging.onrender.com"
).rstrip("/")
TIMEOUT = 30


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def main():
    run_id = uuid.uuid4().hex
    email = f"staging-smoke-{run_id}@example.com"
    password = f"Km!{uuid.uuid4().hex}A9"
    client = requests.Session()
    csrf = None
    kundli_id = None
    registered = False

    try:
        response = client.get(f"{BASE_URL}/healthz", timeout=TIMEOUT)
        require(response.status_code == 200, f"healthz returned {response.status_code}")

        response = client.get(f"{BASE_URL}/api/auth/csrf", timeout=TIMEOUT)
        require(response.status_code == 200, "could not obtain initial CSRF token")
        csrf = response.json()["csrf_token"]

        response = client.post(
            f"{BASE_URL}/api/auth/register",
            json={"display_name": "Staging Smoke Test", "email": email, "password": password},
            headers={"X-CSRF-Token": csrf},
            timeout=TIMEOUT,
        )
        require(response.status_code == 201, f"registration failed: HTTP {response.status_code} {response.text[:200]}")
        registered = True
        payload = response.json()
        csrf = payload["csrf_token"]
        require(payload["user"]["email"] == email, "registered email mismatch")

        response = client.get(f"{BASE_URL}/api/auth/me", timeout=TIMEOUT)
        require(response.status_code == 200 and response.json()["user"]["email"] == email,
                "session not authenticated after registration")

        response = client.post(
            f"{BASE_URL}/api/auth/logout",
            json={},
            headers={"X-CSRF-Token": csrf},
            timeout=TIMEOUT,
        )
        require(response.status_code == 200, "logout after registration failed")
        response = client.get(f"{BASE_URL}/api/auth/me", timeout=TIMEOUT)
        require(response.status_code == 200 and response.json()["user"] is None,
                "session remained authenticated after logout")

        response = client.get(f"{BASE_URL}/api/auth/csrf", timeout=TIMEOUT)
        csrf = response.json()["csrf_token"]
        response = client.post(
            f"{BASE_URL}/api/auth/login",
            json={"email": email, "password": password},
            headers={"X-CSRF-Token": csrf},
            timeout=TIMEOUT,
        )
        require(response.status_code == 200, f"login failed: HTTP {response.status_code} {response.text[:200]}")
        csrf = response.json()["csrf_token"]

        chart = {"kind": "staging-smoke", "d1": {"ascendant": {"sign": "Aries"}}, "planets": []}
        response = client.post(
            f"{BASE_URL}/api/kundlis",
            json={
                "title": f"Smoke {run_id[:8]}",
                "birth_datetime": "2000-01-01T12:00:00+05:30",
                "birth_place": "Jhansi, India",
                "latitude": 25.4484,
                "longitude": 78.5685,
                "chart": chart,
            },
            headers={"X-CSRF-Token": csrf},
            timeout=TIMEOUT,
        )
        require(response.status_code == 201, f"save failed: HTTP {response.status_code} {response.text[:200]}")
        kundli_id = response.json()["id"]

        response = client.get(f"{BASE_URL}/api/kundlis", timeout=TIMEOUT)
        require(response.status_code == 200, "saved Kundli list request failed")
        require(any(item["id"] == kundli_id for item in response.json()["kundlis"]),
                "new Kundli missing from list")

        response = client.get(f"{BASE_URL}/api/kundlis/{kundli_id}", timeout=TIMEOUT)
        require(response.status_code == 200, "reopen saved Kundli failed")
        require(response.json()["chart"] == chart, "saved chart payload did not round-trip")

        deleted_kundli_id = kundli_id
        response = client.post(
            f"{BASE_URL}/api/kundlis/{kundli_id}/delete",
            json={},
            headers={"X-CSRF-Token": csrf},
            timeout=TIMEOUT,
        )
        require(response.status_code == 200, "delete saved Kundli failed")
        kundli_id = None

        response = client.get(f"{BASE_URL}/api/kundlis", timeout=TIMEOUT)
        require(response.status_code == 200, "final list request failed")
        require(not any(item["id"] == deleted_kundli_id for item in response.json()["kundlis"]),
                "deleted Kundli still appears in list")

        response = client.post(
            f"{BASE_URL}/api/auth/logout",
            json={},
            headers={"X-CSRF-Token": csrf},
            timeout=TIMEOUT,
        )
        require(response.status_code == 200, "final logout failed")

        print("PASS: staging register -> logout -> login -> save -> list -> reopen -> delete -> logout")
        print(f"Disposable account: {email}")
        return 0
    finally:
        if kundli_id is not None and csrf:
            try:
                client.post(
                    f"{BASE_URL}/api/kundlis/{kundli_id}/delete",
                    json={},
                    headers={"X-CSRF-Token": csrf},
                    timeout=TIMEOUT,
                )
            except requests.RequestException:
                pass
        if registered and csrf:
            try:
                client.post(
                    f"{BASE_URL}/api/auth/logout",
                    json={},
                    headers={"X-CSRF-Token": csrf},
                    timeout=TIMEOUT,
                )
            except requests.RequestException:
                pass
        client.close()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (requests.RequestException, ValueError, KeyError, RuntimeError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
