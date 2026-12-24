"""Profile Flask chart, PDF and saved-Kundli routes using an isolated temporary SQLite DB.

Run: python tools/profile_http.py --iterations 3
No production credentials, database, or user records are used.
"""
from __future__ import annotations

import argparse
import cProfile
import io
import json
import os
import pstats
import statistics
import tempfile
import time
import uuid
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

REFERENCE = {
    "birth_datetime": "2001-08-14T05:30:00+05:30",
    "latitude": 19.0760,
    "longitude": 72.8777,
    "name": "Benchmark",
    "birth_place": "Mumbai",
}


def measure(client, path, payload, iterations, expected_status, headers=None):
    timings = []
    response = None
    for _ in range(iterations):
        started = time.perf_counter()
        response = client.post(path, json=payload, headers=headers or {})
        timings.append(time.perf_counter() - started)
        if response.status_code != expected_status:
            raise RuntimeError(
                f"{path} returned {response.status_code}: {response.get_data(as_text=True)[:500]}"
            )
    return timings, response


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iterations", type=int, default=3)
    parser.add_argument("--top", type=int, default=40)
    args = parser.parse_args()
    if args.iterations < 1 or args.top < 1:
        parser.error("--iterations and --top must be positive")

    output = Path("profile-output")
    output.mkdir(exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="kundli-http-profile-") as temp_dir:
        db_path = Path(temp_dir) / "profile.sqlite"
        os.environ["DATABASE_URL"] = f"sqlite:///{db_path}"
        os.environ["SECRET_KEY"] = "isolated-profile-only-secret"

        # Import only after DATABASE_URL points at this temporary database.
        from app import app

        app.config.update(TESTING=True, SECRET_KEY="isolated-profile-only-secret")
        client = app.test_client()

        csrf_response = client.get("/api/auth/csrf")
        csrf = csrf_response.get_json()["csrf_token"]
        auth_headers = {"X-CSRF-Token": csrf}
        email = f"profile-{uuid.uuid4().hex}@example.test"
        register = client.post(
            "/api/auth/register",
            json={"email": email, "password": "Temporary-Profile-Only-123", "display_name": "Profiler"},
            headers=auth_headers,
        )
        if register.status_code != 201:
            raise RuntimeError(f"Temporary test account setup failed: {register.status_code}")

        auth_headers = {"X-CSRF-Token": register.get_json()["csrf_token"]}\n\n        chart_payload = {key: REFERENCE[key] for key in ("birth_datetime", "latitude", "longitude")}
        chart_warm = client.post("/api/kundli/d1", json=chart_payload)
        if chart_warm.status_code != 200:
            raise RuntimeError(f"Chart warm-up failed: {chart_warm.status_code}")
        chart_data = chart_warm.get_json()
        pdf_warm = client.post("/api/kundli/report.pdf", json=REFERENCE)
        if pdf_warm.status_code != 200 or not pdf_warm.data.startswith(b"%PDF"):
            raise RuntimeError("PDF warm-up failed")

        save_payload = {
            "title": "Temporary profiler chart",
            "birth_datetime": REFERENCE["birth_datetime"],
            "birth_place": REFERENCE["birth_place"],
            "latitude": REFERENCE["latitude"],
            "longitude": REFERENCE["longitude"],
            "chart": chart_data,
        }
        save_warm = client.post("/api/kundlis", json=save_payload, headers=auth_headers)
        if save_warm.status_code != 201:
            raise RuntimeError(f"Saved-Kundli warm-up failed: {save_warm.status_code}: {save_warm.get_data(as_text=True)[:500]}")
        saved_id = save_warm.get_json()["id"]

        measurements = {}
        profiler = cProfile.Profile()
        profiler.enable()

        measurements["chart_api"], _ = measure(
            client, "/api/kundli/d1", chart_payload, args.iterations, 200
        )
        measurements["pdf_export"], pdf_response = measure(
            client, "/api/kundli/report.pdf", REFERENCE, args.iterations, 200
        )
        if not pdf_response.data.startswith(b"%PDF"):
            raise RuntimeError("PDF response did not contain a PDF document")

        save_times = []
        saved_ids = [saved_id]
        for index in range(args.iterations):
            payload = {**save_payload, "title": f"Temporary profiler chart {index + 1}"}
            started = time.perf_counter()
            response = client.post("/api/kundlis", json=payload, headers=auth_headers)
            save_times.append(time.perf_counter() - started)
            if response.status_code != 201:
                raise RuntimeError(f"Save route returned {response.status_code}")
            saved_ids.append(response.get_json()["id"])
        measurements["save_kundli"] = save_times

        measurements["list_kundlis"] = []
        measurements["get_saved_kundli"] = []
        for saved_id in saved_ids[1:]:
            started = time.perf_counter()
            listing = client.get("/api/kundlis")
            measurements["list_kundlis"].append(time.perf_counter() - started)
            if listing.status_code != 200:
                raise RuntimeError("Saved-Kundli list route failed")

            started = time.perf_counter()
            fetched = client.get(f"/api/kundlis/{saved_id}")
            measurements["get_saved_kundli"].append(time.perf_counter() - started)
            if fetched.status_code != 200:
                raise RuntimeError("Saved-Kundli detail route failed")

        profiler.disable()

        summary = {}
        for name, values in measurements.items():
            summary[name] = {
                "samples_seconds": [round(value, 6) for value in values],
                "mean_seconds": round(statistics.mean(values), 6),
                "median_seconds": round(statistics.median(values), 6),
                "min_seconds": round(min(values), 6),
                "max_seconds": round(max(values), 6),
            }

        profile_path = output / "http-request-profile.prof"
        report_path = output / "http-cumulative-profile.txt"
        profiler.dump_stats(str(profile_path))
        stream = io.StringIO()
        pstats.Stats(profiler, stream=stream).strip_dirs().sort_stats("cumulative").print_stats(args.top)
        report = stream.getvalue()
        report_path.write_text(report, encoding="utf-8")

        result = {
            "environment": "GitHub-hosted Ubuntu / Python 3.11 / temporary SQLite",
            "iterations_per_route": args.iterations,
            "routes": summary,
            "notes": [
                "Includes Flask test-client routing, JSON handling, chart calculation, ReportLab PDF generation and temporary SQLite persistence.",
                "Excludes network latency, Render hardware, external PostgreSQL and real user data.",
                "Account creation is setup only and excluded from measured timings.",
            ],
            "profile_file": str(profile_path),
            "report_file": str(report_path),
        }
        (output / "http-summary.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(json.dumps(result, indent=2))
        print("\nTOP CUMULATIVE HOTSPOTS\n")
        print(report)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
