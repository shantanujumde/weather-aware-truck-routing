import pytest

from trips.alternatives import detour_points, three_routes
from trips.errors import TripError
from trips.route import Route, miles_between

NEW_YORK, LOS_ANGELES = (40.71, -74.0), (34.05, -118.24)


def route(*stops):
    points = [
        (a[0] + (b[0] - a[0]) * i / 50, a[1] + (b[1] - a[1]) * i / 50)
        for a, b in zip(stops, stops[1:], strict=False)
        for i in range(51)
    ]
    length = sum(miles_between(a, b) for a, b in zip(points, points[1:], strict=False))
    return Route.build(points, length, [(0, 0), (len(points) - 1, length * 60)])


def test_three_provider_routes_need_no_detour():
    calls = []
    offered = [route((40, -100), (lat, -97), (40, -94)) for lat in (40, 42, 38)]

    def find(stops, count):
        calls.append(count)
        return offered

    assert three_routes((40, -100), (40, -94), find) == offered
    assert calls == [2]


def test_detours_fill_the_gap_and_repeats_are_dropped():
    def find(stops, count):
        return [route(*stops)] * 2 if count else [route(*stops)]

    routes = three_routes(NEW_YORK, LOS_ANGELES, find)
    assert len(routes) == 3
    assert routes[0].length_miles < 1.4 * miles_between(NEW_YORK, LOS_ANGELES)


def test_short_trips_also_get_detour_points():
    a, b = (41.88, -87.63), (43.04, -87.91)
    assert detour_points(a, b, [route(a, b)])


def test_failed_detour_keeps_the_routes_found():
    def find(stops, count):
        if len(stops) == 3:
            raise TripError("busy", "busy")
        return [route(*stops)]

    assert len(three_routes(NEW_YORK, LOS_ANGELES, find)) == 1


def test_no_route():
    with pytest.raises(TripError):
        three_routes(NEW_YORK, LOS_ANGELES, lambda stops, count: [])
