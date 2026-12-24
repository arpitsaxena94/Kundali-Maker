"""Validate local birth times against historical IANA timezone transitions."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo


class NonexistentLocalTimeError(ValueError):
    """The wall-clock time was skipped by a daylight-saving transition."""


class AmbiguousLocalTimeError(ValueError):
    """The wall-clock time occurred twice during a daylight-saving transition."""


def local_utc_offset(local_naive: datetime, zone_name: str) -> str:
    """Return an ISO UTC offset, rejecting DST gaps and repeated wall-clock times."""
    if local_naive.tzinfo is not None:
        raise ValueError("local_naive must not include timezone information")

    zone = ZoneInfo(zone_name)
    valid = []
    for fold in (0, 1):
        candidate = local_naive.replace(tzinfo=zone, fold=fold)
        round_trip = candidate.astimezone(timezone.utc).astimezone(zone)
        if round_trip.replace(tzinfo=None) == local_naive:
            valid.append(candidate)

    distinct_offsets = {candidate.utcoffset() for candidate in valid}
    if not valid:
        raise NonexistentLocalTimeError(
            "This local birth time does not exist because clocks moved forward. "
            "Check the recorded birth time."
        )
    if len(distinct_offsets) > 1:
        raise AmbiguousLocalTimeError(
            "This local birth time occurred twice because clocks moved back. "
            "The exact UTC offset is needed to calculate the chart accurately."
        )

    offset = valid[0].utcoffset()
    minutes = int(offset.total_seconds() // 60)
    sign = "+" if minutes >= 0 else "-"
    hours, mins = divmod(abs(minutes), 60)
    return f"{sign}{hours:02d}:{mins:02d}"
