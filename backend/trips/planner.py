"""Turn a trip request into three scored routes and a recommendation."""

from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from functools import cache
from zoneinfo import ZoneInfo

from timezonefinder import TimezoneFinder

from .alternatives import ROUTE_COUNT, three_routes
from .driver_rest import RestStop, elapsed_seconds, rest_stops
from .providers import tomtom
from .providers.open_meteo import HourlyForecast, fetch_forecasts
from .recommendation import RouteScore, recommend
from .risk import Assessment, Risk, Weather, assess
from .route import Point, Route, checkpoint_miles, coverage, road_labels, simplify

LINE_TOLERANCE = 0.0008
"""Degrees, about 90 yards. Keeps the map line accurate and the response small."""
CORRIDOR_TOLERANCE = 0.02
TRUCK_POSITION_MINUTES = 10
SLIDER_HOURS = 48


@dataclass(frozen=True)
class Trip:
    origin: Point
    destination: Point
    departure: datetime
    load_lb: float
    interval_miles: int
    include_rest: bool


@dataclass(frozen=True)
class Checkpoint:
    mile: float
    start_mile: float
    end_mile: float
    point: Point
    eta: datetime


@cache
def _timezone_finder() -> TimezoneFinder:
    return TimezoneFinder()


def timezone_name(point: Point) -> str:
    return _timezone_finder().timezone_at(lat=point[0], lng=point[1]) or "UTC"


def plan_trip(trip: Trip) -> dict:
    routes = three_routes(
        trip.origin,
        trip.destination,
        lambda stops, count: tomtom.find_routes(stops, trip.departure, trip.load_lb, count),
    )
    schedules = [rest_stops(route.driving_seconds, trip.include_rest) for route in routes]
    checkpoints = [
        place_checkpoints(route, stops, trip)
        for route, stops in zip(routes, schedules, strict=True)
    ]

    # One weather request for all routes, so shared roads are fetched once.
    everything = [c for group in checkpoints for c in group]
    forecasts = iter(
        fetch_forecasts(
            [c.point for c in everything], trip.departure, max(c.eta for c in everything)
        )
    )

    labels = road_labels(routes)
    results, scores = [], []
    for index, (route, stops, group) in enumerate(zip(routes, schedules, checkpoints, strict=True)):
        route_id = "ABC"[index]
        weather = [_weather_at(c, next(forecasts)) for c in group]
        assessments = [assess(w, trip.load_lb) for w in weather]
        score = score_route(route_id, route, stops, group, assessments)
        scores.append(score)
        description = _describe_route(route, stops, trip, group, weather, assessments, score)
        results.append({**description, "roads": labels[index]})

    recommendation = recommend(scores)
    return {
        "departure": trip.departure.isoformat(),
        "timezone": timezone_name(trip.origin),
        "load_lb": trip.load_lb,
        "interval_miles": trip.interval_miles,
        "include_rest": trip.include_rest,
        "routes": results,
        "recommendation": asdict(recommendation),
        "notice": _notice(len(routes)),
    }


def place_checkpoints(route: Route, stops: list[RestStop], trip: Trip) -> list[Checkpoint]:
    miles = checkpoint_miles(route.length_miles, trip.interval_miles)
    return [
        Checkpoint(
            mile=mile,
            start_mile=start,
            end_mile=end,
            point=route.point_at(mile),
            eta=trip.departure + timedelta(seconds=elapsed_seconds(route.seconds_at(mile), stops)),
        )
        for mile, (start, end) in zip(miles, coverage(miles), strict=True)
    ]


def score_route(
    route_id: str,
    route: Route,
    stops: list[RestStop],
    checkpoints: list[Checkpoint],
    assessments: list[Assessment],
) -> RouteScore:
    miles: dict[Risk | None, float] = defaultdict(float)
    for checkpoint, assessment in zip(checkpoints, assessments, strict=True):
        miles[assessment.level] += checkpoint.end_mile - checkpoint.start_mile
    unknown = miles.pop(None, 0.0)
    return RouteScore(
        route_id=route_id,
        miles_by_level=dict(miles),
        unknown_miles=unknown,
        total_seconds=elapsed_seconds(route.driving_seconds, stops),
    )


def truck_positions(route: Route, stops: list[RestStop]) -> list[list[float]]:
    """Return [lon, lat] every 10 minutes from departure, ending at arrival or hour 48."""
    positions = []
    total = elapsed_seconds(route.driving_seconds, stops)
    for minute in range(0, SLIDER_HOURS * 60 + 1, TRUCK_POSITION_MINUTES):
        elapsed = minute * 60
        rested = 0.0
        for stop in stops:
            begins = stop.driving_seconds + rested
            if elapsed <= begins:
                break
            rested += min(stop.duration_seconds, elapsed - begins)
        positions.append(_lon_lat(route.point_at(route.mile_at(elapsed - rested))))
        if elapsed >= total:
            break
    return positions


def _weather_at(checkpoint: Checkpoint, forecast: HourlyForecast) -> Weather | None:
    return forecast.at(checkpoint.eta)


def _describe_route(
    route: Route,
    stops: list[RestStop],
    trip: Trip,
    checkpoints: list[Checkpoint],
    weather: list[Weather | None],
    assessments: list[Assessment],
    score: RouteScore,
) -> dict:
    levels = [a.level for a in assessments if a.level is not None]
    return {
        "id": score.route_id,
        "distance_miles": round(route.length_miles, 1),
        "driving_seconds": round(route.driving_seconds),
        "total_seconds": round(score.total_seconds),
        "arrival": checkpoints[-1].eta.isoformat(),
        "arrival_timezone": timezone_name(trip.destination),
        "worst_level": max(levels) if levels else None,
        "average_risk": round(score.average_risk, 2),
        "miles_by_level": [round(score.miles(level), 1) for level in Risk],
        "unknown_miles": round(score.unknown_miles, 1),
        "checkpoints": [
            {
                "mile": round(c.mile, 1),
                "position": _lon_lat(c.point),
                "eta": c.eta.isoformat(),
                "timezone": timezone_name(c.point),
                "level": a.level,
                "cause": a.cause,
                "raised_by_load": a.raised_by_load,
                "weather": w and asdict(w),
            }
            for c, w, a in zip(checkpoints, weather, assessments, strict=True)
        ],
        "segments": _segments(route, checkpoints, assessments),
        "rest_stops": [_describe_stop(stop, stops, route, trip) for stop in stops],
        "truck_positions": truck_positions(route, stops),
        "corridor": [_lon_lat(p) for p in simplify(route.points, CORRIDOR_TOLERANCE)],
    }


def _segments(
    route: Route, checkpoints: list[Checkpoint], assessments: list[Assessment]
) -> list[dict]:
    """Join neighbouring stretches with the same risk into one coloured line."""
    runs: list[list] = []
    for checkpoint, assessment in zip(checkpoints, assessments, strict=True):
        if runs and runs[-1][0] == assessment.level:
            runs[-1][2] = checkpoint.end_mile
        else:
            runs.append([assessment.level, checkpoint.start_mile, checkpoint.end_mile])
    return [
        {
            "level": level,
            "miles": round(end - start, 1),
            "coordinates": [_lon_lat(p) for p in simplify(route.slice(start, end), LINE_TOLERANCE)],
        }
        for level, start, end in runs
    ]


def _describe_stop(stop: RestStop, stops: list[RestStop], route: Route, trip: Trip) -> dict:
    mile = route.mile_at(stop.driving_seconds)
    point = route.point_at(mile)
    begins = trip.departure + timedelta(seconds=elapsed_seconds(stop.driving_seconds, stops))
    return {
        "kind": stop.kind,
        "mile": round(mile, 1),
        "position": _lon_lat(point),
        "starts": begins.isoformat(),
        "timezone": timezone_name(point),
        "duration_seconds": stop.duration_seconds,
    }


def _notice(count: int) -> str | None:
    if count >= ROUTE_COUNT:
        return None
    found = "Only one route was" if count == 1 else f"Only {count} different routes were"
    return f"{found} found for this trip."


def _lon_lat(point: Point) -> list[float]:
    return [round(point[1], 5), round(point[0], 5)]


def local_departure(naive: datetime, origin: Point) -> datetime:
    """Read a time without an offset as local time at the origin."""
    return naive.replace(tzinfo=ZoneInfo(timezone_name(origin)))
