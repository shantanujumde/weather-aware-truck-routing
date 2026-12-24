"""Weather risk rules from the brief. Pure functions, no I/O."""

from dataclasses import dataclass
from enum import IntEnum

HEAVY_LOAD_LB = 30_000
VERY_HEAVY_LOAD_LB = 40_000


class Risk(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4


@dataclass(frozen=True)
class Weather:
    """Conditions for one hour. None means the forecast has no value."""

    gust_mph: float | None
    wind_mph: float | None
    rain_in_hr: float | None
    snow_in_hr: float | None


@dataclass(frozen=True)
class Assessment:
    """`level` is None when a value is missing, so a gap is never read as safe."""

    level: Risk | None
    cause: str | None = None
    raised_by_load: bool = False


def wind_risk(mph: float, load_lb: float) -> Risk:
    """Classify wind, then apply the load rules."""
    if mph >= 55:
        return Risk.NO_TRAVEL
    if mph >= 45:
        return Risk.NO_TRAVEL if load_lb > HEAVY_LOAD_LB else Risk.SEVERE
    if mph >= 35:
        return Risk.SEVERE if load_lb > VERY_HEAVY_LOAD_LB else Risk.HIGH
    return Risk.MODERATE if mph >= 25 else Risk.LOW


def rain_risk(inches_per_hour: float) -> Risk:
    return _precipitation_risk(inches_per_hour, 0.10, 0.25, 0.50, 1.00)


def snow_risk(inches_per_hour: float) -> Risk:
    return _precipitation_risk(inches_per_hour, 0.5, 1.0, 2.0, 3.0)


def _precipitation_risk(
    rate: float, moderate: float, high: float, severe: float, no_travel: float
) -> Risk:
    """A shared limit belongs to the higher band. No Travel is the exception: it needs more."""
    if rate > no_travel:
        return Risk.NO_TRAVEL
    if rate >= severe:
        return Risk.SEVERE
    if rate >= high:
        return Risk.HIGH
    return Risk.MODERATE if rate >= moderate else Risk.LOW


def assess(weather: Weather | None, load_lb: float) -> Assessment:
    """Return the worst of wind, rain and snow. Gusts, not steady wind, are scored."""
    if (
        weather is None
        or weather.gust_mph is None
        or weather.rain_in_hr is None
        or weather.snow_in_hr is None
    ):
        return Assessment(level=None)

    levels = {
        "wind": wind_risk(weather.gust_mph, load_lb),
        "rain": rain_risk(weather.rain_in_hr),
        "snow": snow_risk(weather.snow_in_hr),
    }
    cause = max(levels, key=levels.__getitem__)
    level = levels[cause]
    if level is Risk.LOW:
        return Assessment(level=level)
    raised = cause == "wind" and level > wind_risk(weather.gust_mph, load_lb=0)
    return Assessment(level=level, cause=cause, raised_by_load=raised)
