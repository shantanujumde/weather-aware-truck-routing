"""Hourly forecasts from Open-Meteo, shared between nearby points and kept for one hour."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from itertools import batched

import httpx
from django.core.cache import cache

from ..errors import TripError
from ..risk import Weather
from ..route import Point

URL = "https://api.open-meteo.com/v1/forecast"
FORECAST_DAYS = 16
CACHE_SECONDS = 3600
BATCH_SIZE = 100
MAX_LOCATIONS = 250
CELL_SIZES = (0.1, 0.2, 0.25, 0.5, 1.0)
"""Degrees. Points in the same cell share a forecast. 0.1 degrees is about 7 miles."""

VARIABLES = ("wind_gusts_10m", "wind_speed_10m", "rain", "showers", "snowfall")

_client = httpx.Client(timeout=httpx.Timeout(30, connect=8))


@dataclass(frozen=True)
class HourlyForecast:
    first_hour: int
    """Unix time of the first row."""
    rows: list[Weather]

    def at(self, moment: datetime) -> Weather | None:
        """Return the hour that contains `moment`.

        Open-Meteo labels gusts, rain and snow with the end of the hour they cover, so an
        arrival at 14:20 uses the 15:00 row.
        """
        hour = -(-int(moment.timestamp()) // 3600)
        index = hour - self.first_hour // 3600
        return self.rows[index] if 0 <= index < len(self.rows) else None


def fetch_forecasts(points: list[Point], start: datetime, end: datetime) -> list[HourlyForecast]:
    """Return one forecast per point, covering `start` to `end` where a forecast exists."""
    size = next(
        (s for s in CELL_SIZES if len({_cell(p, s) for p in points}) <= MAX_LOCATIONS),
        CELL_SIZES[-1],
    )
    cells = [_cell(point, size) for point in points]

    today = datetime.now(UTC).date()
    last_day = today + timedelta(days=FORECAST_DAYS - 1)
    first = min(max(start.astimezone(UTC).date(), today), last_day)
    last = min((end + timedelta(hours=1)).astimezone(UTC).date(), last_day)
    last = max(first, last)

    keys = {cell: f"wx:{cell[0]}:{cell[1]}:{first}:{last}" for cell in cells}
    cached = cache.get_many(keys.values())
    found = {cell: cached[key] for cell, key in keys.items() if key in cached}
    missing = [cell for cell in keys if cell not in found]

    if missing:
        batches = list(batched(missing, BATCH_SIZE))
        with ThreadPoolExecutor(max_workers=3) as pool:
            for batch, forecasts in zip(
                batches, pool.map(lambda b: _request(b, first, last), batches), strict=True
            ):
                found.update(zip(batch, forecasts, strict=True))
        cache.set_many({keys[cell]: found[cell] for cell in missing}, CACHE_SECONDS)

    return [found[cell] for cell in cells]


def _cell(point: Point, size: float) -> Point:
    return (round(round(point[0] / size) * size, 2), round(round(point[1] / size) * size, 2))


def _request(cells: tuple[Point, ...], first: date, last: date) -> list[HourlyForecast]:
    params = {
        "latitude": ",".join(str(lat) for lat, _ in cells),
        "longitude": ",".join(str(lon) for _, lon in cells),
        "hourly": ",".join(VARIABLES),
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timeformat": "unixtime",
        "timezone": "GMT",
        "start_date": first.isoformat(),
        "end_date": last.isoformat(),
    }
    try:
        response = _client.get(URL, params=params)
    except httpx.HTTPError as error:
        raise TripError(
            "weather_down", "The weather service did not respond. Try again.", 502
        ) from error
    if response.status_code == 429:
        raise TripError("busy", "The weather service is busy. Wait a minute and try again.", 503)
    if response.status_code != 200:
        raise TripError("weather_down", "The weather service returned an error.", 502)
    data = response.json()
    return [parse_hourly(item["hourly"]) for item in (data if isinstance(data, list) else [data])]


def parse_hourly(hourly: dict) -> HourlyForecast:
    rows = []
    for gust, wind, rain, showers, snow in zip(*(hourly[v] for v in VARIABLES), strict=True):
        # Open-Meteo reports steady rain and showers separately. The road gets both.
        total_rain = None if rain is None or showers is None else rain + showers
        rows.append(Weather(gust, wind, total_rain, snow))
    return HourlyForecast(first_hour=hourly["time"][0], rows=rows)
