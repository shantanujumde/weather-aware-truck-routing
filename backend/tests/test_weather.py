from datetime import UTC, datetime, timedelta

import pytest

from trips.providers import open_meteo
from trips.providers.open_meteo import HourlyForecast, fetch_forecasts, parse_hourly
from trips.risk import Weather

START = datetime(2027, 1, 5, 0, tzinfo=UTC)


def forecast(hours=24):
    return HourlyForecast(int(START.timestamp()), [Weather(h, h, 0, 0) for h in range(hours)])


@pytest.mark.parametrize(
    ("hour", "minute", "row"), [(14, 0, 14), (14, 1, 15), (14, 20, 15), (14, 59, 15), (0, 0, 0)]
)
def test_arrival_uses_the_hour_that_contains_it(hour, minute, row):
    assert forecast().at(START.replace(hour=hour, minute=minute)).gust_mph == row


def test_outside_the_forecast_is_missing():
    assert forecast().at(START - timedelta(hours=1)) is None
    assert forecast().at(START + timedelta(hours=24)) is None


def test_rain_and_showers_are_added():
    parsed = parse_hourly(
        {
            "time": [0, 3600],
            "wind_gusts_10m": [30, 31],
            "wind_speed_10m": [10, 11],
            "rain": [0.1, 0.1],
            "showers": [0.2, None],
            "snowfall": [0, 0],
        }
    )
    assert parsed.rows[0].rain_in_hr == pytest.approx(0.3)
    assert parsed.rows[1].rain_in_hr is None


def test_nearby_points_share_requests_and_the_cache(monkeypatch):
    requested = []

    def fake(cells, first, last):
        requested.extend(cells)
        return [forecast() for _ in cells]

    monkeypatch.setattr(open_meteo, "_request", fake)
    now = datetime.now(UTC)
    points = [(41.001, -87.001), (41.002, -87.002), (42.0, -88.0)]
    assert len(fetch_forecasts(points, now, now)) == 3
    assert requested == [(41.0, -87.0), (42.0, -88.0)]
    fetch_forecasts(points, now, now)
    assert len(requested) == 2


def test_very_long_trips_stay_under_the_location_limit(monkeypatch):
    requested = []
    monkeypatch.setattr(
        open_meteo, "_request", lambda c, a, b: requested.extend(c) or [forecast() for _ in c]
    )
    now = datetime.now(UTC)
    fetch_forecasts([(40.0, -120 + i * 0.1) for i in range(500)], now, now)
    assert len(requested) <= open_meteo.MAX_LOCATIONS
