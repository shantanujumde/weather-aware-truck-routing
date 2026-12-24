"""Simplified US driver rest rules (49 CFR 395.3) for one driver who starts rested.

The 14-hour duty window never applies because the plan contains only driving and rest.
Weekly limits and the bad-weather extension are ignored.
"""

from dataclasses import dataclass

HOUR = 3600
BREAK_AFTER = 8 * HOUR
BREAK_LENGTH = HOUR // 2
SHIFT_LIMIT = 11 * HOUR
SLEEP_LENGTH = 10 * HOUR


@dataclass(frozen=True)
class RestStop:
    driving_seconds: float
    """Driving time completed when the stop begins."""
    duration_seconds: int
    kind: str


def rest_stops(total_driving_seconds: float, enabled: bool = True) -> list[RestStop]:
    """List the stops needed. No stop is added when the trip ends exactly at a limit."""
    if not enabled:
        return []
    stops = []
    shift_start = 0
    while shift_start + BREAK_AFTER < total_driving_seconds:
        stops.append(RestStop(shift_start + BREAK_AFTER, BREAK_LENGTH, "break"))
        shift_start += SHIFT_LIMIT
        if shift_start < total_driving_seconds:
            stops.append(RestStop(shift_start, SLEEP_LENGTH, "sleep"))
    return stops


def elapsed_seconds(driving_seconds: float, stops: list[RestStop]) -> float:
    """Convert driving time to time since departure. A point at a stop is reached before resting."""
    rested = sum(s.duration_seconds for s in stops if s.driving_seconds < driving_seconds)
    return driving_seconds + rested
