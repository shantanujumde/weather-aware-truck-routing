"""End-to-end API tests with the two outside services replaced."""

from datetime import UTC, datetime, timedelta

import httpx
import pytest
from rest_framework.test import APIClient

from trips import heatmap, planner
from trips.providers import tomtom
from trips.providers.open_meteo import HourlyForecast
from trips.risk import Weather
from trips.route import Route, miles_between

ORIGIN, DESTINATION = (40.0, -100.0), (40.0, -90.0)
STORMY_LATITUDE = 41.5


def make_route(bend: float, hours: float) -> Route:
    middle = (40 + bend, -95.0)
    points = [
        (a[0] + (b[0] - a[0]) * i / 100, a[1] + (b[1] - a[1]) * i / 100)
        for a, b in ((ORIGIN, middle), (middle, DESTINATION))
        for i in range(101)
    ]
    length = sum(miles_between(a, b) for a, b in zip(points, points[1:], strict=False))
    return Route.build(points, length, [(0, 0), (201, hours * 3600)], road_miles={"I-80": length})


@pytest.fixture
def services(monkeypatch):
    """The northern route is fastest and has 47 mph gusts. The others are calm."""

    def forecasts(points, start, end):
        first = int(start.timestamp()) // 3600 * 3600 - 3600
        return [
            HourlyForecast(
                first, [Weather(47 if lat > STORMY_LATITUDE else 10, 8, 0.0, 0.0)] * 24 * 5
            )
            for lat, _ in points
        ]

    routes = [make_route(2, 9), make_route(0, 10), make_route(-2, 12)]
    monkeypatch.setattr(tomtom, "find_routes", lambda *args: routes)
    monkeypatch.setattr(planner, "fetch_forecasts", forecasts)
    monkeypatch.setattr(heatmap, "fetch_forecasts", forecasts)


def body(**changes):
    return {
        "origin": {"lat": ORIGIN[0], "lon": ORIGIN[1]},
        "destination": {"lat": DESTINATION[0], "lon": DESTINATION[1]},
        "departure": None,
        "load_lb": 20_000,
        "interval_miles": 25,
        **changes,
    }


def post(path, data):
    return APIClient().post(path, data, format="json")


def test_plan(services):
    response = post("/api/plan", body())
    assert response.status_code == 200, response.data
    data = response.json()
    assert [r["id"] for r in data["routes"]] == ["A", "B", "C"]
    assert data["recommendation"]["route_id"] == "B"
    assert "Fastest" not in data["recommendation"]["reason"]
    assert data["notice"] is None

    stormy = data["routes"][0]
    assert stormy["worst_level"] == 3
    for route in data["routes"]:
        assert sum(route["miles_by_level"]) == pytest.approx(route["distance_miles"], abs=0.5)
        assert route["checkpoints"][0]["mile"] == 0
        assert route["checkpoints"][-1]["mile"] == route["distance_miles"]
        assert route["checkpoints"][-1]["eta"] == route["arrival"]
        assert route["segments"][0]["coordinates"][0] == [-100.0, 40.0]
        assert route["segments"][-1]["coordinates"][-1] == [-90.0, 40.0]
        for before, after in zip(route["segments"], route["segments"][1:], strict=False):
            assert before["coordinates"][-1] == after["coordinates"][0]


def test_heavy_load_turns_severe_into_no_travel(services):
    route = post("/api/plan", body(load_lb=35_000)).json()["routes"][0]
    assert route["worst_level"] == 4
    worst = max(route["checkpoints"], key=lambda c: c["level"])
    assert (worst["cause"], worst["raised_by_load"]) == ("wind", True)


def test_rest_changes_arrival_but_not_driving_time(services):
    rested = post("/api/plan", body()).json()["routes"][2]
    direct = post("/api/plan", body(include_rest=False)).json()["routes"][2]
    assert rested["driving_seconds"] == direct["driving_seconds"] == 12 * 3600
    assert rested["total_seconds"] - direct["total_seconds"] == 10.5 * 3600
    assert [s["kind"] for s in rested["rest_stops"]] == ["break", "sleep"]
    # The truck stands still while the driver sleeps: hour 12 and hour 20 are the same place.
    assert rested["truck_positions"][72] == rested["truck_positions"][120]


def test_departure_is_read_in_the_origin_timezone(services):
    day = (datetime.now(UTC) + timedelta(days=3)).date()
    data = post("/api/plan", body(departure=f"{day}T08:00")).json()
    departure = datetime.fromisoformat(data["departure"])
    assert data["timezone"] == "America/Chicago"
    assert departure.astimezone(UTC).hour in (13, 14)  # Summer or winter time.


@pytest.mark.parametrize(
    ("changes", "words"),
    [
        ({"departure": "2020-01-01T08:00"}, "in the past"),
        ({"departure": "2099-01-01T08:00"}, "within 14 days"),
        ({"departure": "soon"}, "valid departure"),
        ({"interval_miles": 30}, "interval_miles"),
        ({"load_lb": -1}, "load_lb"),
        ({"destination": {"lat": 40.0, "lon": -100.0}}, "different places"),
    ],
)
def test_bad_input(services, changes, words):
    response = post("/api/plan", body(**changes))
    assert response.status_code == 400
    assert words in response.json()["error"]["message"]


def test_heatmap(services):
    data = post(
        "/api/heatmap",
        {
            "departure": datetime.now(UTC).isoformat(),
            "load_lb": 35_000,
            "paths": [[[-100, 40], [-95, 42], [-90, 40]], [[-100, 40], [-90, 40]]],
        },
    ).json()
    count = len(data["grid"]["cells"])
    assert 20 < count <= heatmap.MAX_POINTS
    for layer in data["layers"].values():
        assert len(layer) == 49
        assert {len(hour) for hour in layer} == {count}
    assert set(data["layers"]["risk"][0]) == {0, 4}


@pytest.mark.parametrize("status", [400, 403, 429, 500])
def test_service_errors_are_clear_and_hide_the_key(monkeypatch, settings_key, status):
    transport = httpx.MockTransport(lambda request: httpx.Response(status, text=str(request.url)))
    monkeypatch.setattr(tomtom, "_client", httpx.Client(base_url="https://x", transport=transport))
    response = post("/api/plan", body())
    assert response.status_code in (422, 502, 503)
    assert settings_key not in response.content.decode()


@pytest.fixture
def settings_key(monkeypatch):
    from django.conf import settings

    monkeypatch.setattr(settings, "TOMTOM_API_KEY", "very-private")
    return "very-private"
