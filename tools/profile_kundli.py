"""Profile end-to-end Kundli generation with a fixed, non-personal reference chart.

Run: python tools/profile_kundli.py --iterations 3
The script writes a cProfile dump and a cumulative-time report to profile-output/.
"""
from __future__ import annotations

import argparse
import cProfile
import io
import json
import pstats
import statistics
import time
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from astrology_engine import calculate_chart


REFERENCE_BIRTH = "2001-08-14T05:30:00+05:30"
REFERENCE_LATITUDE = 19.0760
REFERENCE_LONGITUDE = 72.8777


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iterations", type=int, default=3)
    parser.add_argument("--top", type=int, default=30)
    args = parser.parse_args()
    if args.iterations < 1 or args.top < 1:
        parser.error("--iterations and --top must be positive")

    output = Path("profile-output")
    output.mkdir(exist_ok=True)

    # Warm up imports and Swiss Ephemeris file/cache paths; do not include this in timings.
    calculate_chart(REFERENCE_BIRTH, REFERENCE_LATITUDE, REFERENCE_LONGITUDE)

    timings: list[float] = []
    profiler = cProfile.Profile()
    profiler.enable()
    for _ in range(args.iterations):
        started = time.perf_counter()
        chart = calculate_chart(
            REFERENCE_BIRTH, REFERENCE_LATITUDE, REFERENCE_LONGITUDE
        )
        timings.append(time.perf_counter() - started)
        # Guard against accidentally profiling a partial/failed chart response.
        required = ("planets", "navamsha_d9", "vimshottari_dasha", "divisional_time_sensitivity")
        missing = [key for key in required if key not in chart]
        if missing:
            raise RuntimeError(f"Chart response missing required sections: {missing}")
    profiler.disable()

    profile_path = output / "kundli-generation.prof"
    report_path = output / "cumulative-profile.txt"
    profiler.dump_stats(str(profile_path))

    stream = io.StringIO()
    stats = pstats.Stats(profiler, stream=stream).strip_dirs()
    stats.sort_stats("cumulative").print_stats(args.top)
    report = stream.getvalue()
    report_path.write_text(report, encoding="utf-8")

    summary = {
        "reference_birth": REFERENCE_BIRTH,
        "iterations": args.iterations,
        "seconds": [round(value, 6) for value in timings],
        "mean_seconds": round(statistics.mean(timings), 6),
        "median_seconds": round(statistics.median(timings), 6),
        "min_seconds": round(min(timings), 6),
        "max_seconds": round(max(timings), 6),
        "profile_file": str(profile_path),
        "report_file": str(report_path),
    }
    summary_path = output / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print("\nTOP CUMULATIVE HOTSPOTS\n")
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
