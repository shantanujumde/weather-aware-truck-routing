"""Always aim for three clearly different routes."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

from .errors import TripError
from .route import Point, Route, miles_between, overlap

ROUTE_COUNT = 3
MAX_OVERLAP = 0.8
MAX_DETOUR = 1.35
"""Longest detour to try, as a multiple of the straight-line distance."""

# Large cities on the interstate network, used as detour points.
HUBS: dict[str, Point] = {
    "Albuquerque": (35.084, -106.650), "Amarillo": (35.199, -101.845),
    "Atlanta": (33.749, -84.388), "Billings": (45.783, -108.501),
    "Birmingham": (33.519, -86.810), "Boise": (43.615, -116.202),
    "Buffalo": (42.887, -78.879), "Charlotte": (35.227, -80.843),
    "Cheyenne": (41.140, -104.820), "Chicago": (41.878, -87.630),
    "Cincinnati": (39.103, -84.512), "Cleveland": (41.499, -81.694),
    "Columbus": (39.961, -82.999), "Dallas": (32.777, -96.797),
    "Denver": (39.739, -104.990), "Des Moines": (41.587, -93.625),
    "El Paso": (31.762, -106.485), "Fargo": (46.877, -96.790),
    "Houston": (29.760, -95.370), "Indianapolis": (39.768, -86.158),
    "Jacksonville": (30.332, -81.656), "Kansas City": (39.100, -94.578),
    "Knoxville": (35.961, -83.921), "Las Vegas": (36.170, -115.140),
    "Little Rock": (34.746, -92.290), "Los Angeles": (34.052, -118.244),
    "Memphis": (35.150, -90.049), "Minneapolis": (44.978, -93.265),
    "Nashville": (36.163, -86.781), "New Orleans": (29.951, -90.072),
    "Oklahoma City": (35.468, -97.516), "Omaha": (41.257, -95.935),
    "Philadelphia": (39.953, -75.165), "Phoenix": (33.448, -112.074),
    "Pittsburgh": (40.441, -79.996), "Portland": (45.515, -122.679),
    "Raleigh": (35.780, -78.639), "Reno": (39.530, -119.814),
    "Richmond": (37.541, -77.436), "Roanoke": (37.271, -79.941),
    "Sacramento": (38.582, -121.494), "Salt Lake City": (40.761, -111.891),
    "San Antonio": (29.425, -98.494), "Shreveport": (32.525, -93.750),
    "Sioux Falls": (43.546, -96.731), "Spokane": (47.659, -117.426),
    "St. Louis": (38.627, -90.199), "Tucson": (32.222, -110.975),
    "Wichita": (37.687, -97.330),
}  # fmt: skip

RouteFinder = Callable[[list[Point], int], list[Route]]
"""Takes the stops and the number of alternatives wanted."""


def three_routes(origin: Point, destination: Point, find: RouteFinder) -> list[Route]:
    """Return up to three distinct routes, adding detours when the provider offers fewer."""
    routes = distinct(find([origin, destination], ROUTE_COUNT - 1))
    if not routes:
        raise TripError("no_route", "No truck route was found between these places.", 422)
    if len(routes) >= ROUTE_COUNT:
        return routes[:ROUTE_COUNT]

    def detour(via: Point) -> list[Route]:
        try:
            return find([origin, via, destination], 0)
        except TripError:
            return []  # One failed detour must not lose the routes already found.

    with ThreadPoolExecutor(max_workers=3) as pool:
        for extra in pool.map(detour, detour_points(origin, destination, routes)):
            routes = distinct(routes + extra)
    return routes[:ROUTE_COUNT]


def distinct(routes: list[Route]) -> list[Route]:
    """Drop each route that mostly repeats an earlier one."""
    kept: list[Route] = []
    for route in routes:
        if all(overlap(route, other) <= MAX_OVERLAP for other in kept):
            kept.append(route)
    return kept


def detour_points(
    origin: Point, destination: Point, routes: list[Route], count: int = 3
) -> list[Point]:
    """Pick reachable cities away from the routes we have, shortest detour first."""
    direct = miles_between(origin, destination)

    def detour_ratio(via: Point) -> float:
        return (miles_between(origin, via) + miles_between(via, destination)) / max(direct, 1)

    # Look at a sample of each route. Every point would be slow and no more accurate.
    samples = [r.point_at(r.length_miles * i / 100) for r in routes for i in range(101)]
    clearance = max(direct * 0.05, 5)

    def is_useful(via: Point) -> bool:
        return (
            detour_ratio(via) <= MAX_DETOUR
            and min(miles_between(via, end) for end in (origin, destination)) > direct * 0.15
            and min(miles_between(via, p) for p in samples) > clearance
        )

    useful = sorted(
        filter(is_useful, [*HUBS.values(), *_side_points(origin, destination)]), key=detour_ratio
    )
    chosen: list[Point] = []
    for via in useful:
        if len(chosen) < count and all(miles_between(via, c) > direct * 0.1 for c in chosen):
            chosen.append(via)
    return chosen


def _side_points(origin: Point, destination: Point) -> list[Point]:
    """Points either side of the midpoint, for trips too short to pass near a hub."""
    if miles_between(origin, destination) > 250:
        return []
    middle = ((origin[0] + destination[0]) / 2, (origin[1] + destination[1]) / 2)
    d_lat, d_lon = destination[0] - origin[0], destination[1] - origin[1]
    return [
        (middle[0] + sign * share * d_lon * 0.77, middle[1] - sign * share * d_lat / 0.77)
        for share in (0.2, 0.3)
        for sign in (1, -1)
    ]
