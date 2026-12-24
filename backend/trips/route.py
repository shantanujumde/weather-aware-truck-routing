"""Route geometry and timing. Coordinates are (latitude, longitude)."""

from bisect import bisect_right
from dataclasses import dataclass, field
from itertools import accumulate, pairwise
from math import asin, ceil, cos, radians, sin, sqrt

from shapely import LineString

EARTH_RADIUS_MILES = 3958.8
METERS_PER_MILE = 1609.344

Point = tuple[float, float]


def miles_between(a: Point, b: Point) -> float:
    lat_a, lat_b = radians(a[0]), radians(b[0])
    h = sin((lat_b - lat_a) / 2) ** 2 + cos(lat_a) * cos(lat_b) * sin(radians(b[1] - a[1]) / 2) ** 2
    return 2 * EARTH_RADIUS_MILES * asin(sqrt(min(1.0, h)))


def interpolate(x: float, xs: list[float], ys: list[float]) -> float:
    """Linear interpolation over sorted `xs`, clamped at both ends."""
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    i = bisect_right(xs, x)
    span = xs[i] - xs[i - 1]
    return ys[i - 1] + (ys[i] - ys[i - 1]) * (x - xs[i - 1]) / span


@dataclass(frozen=True)
class Route:
    points: list[Point]
    miles: list[float]
    """Distance from the start at each point."""
    timed_miles: list[float]
    timed_seconds: list[float]
    """Driving time at each entry of `timed_miles`."""
    road_miles: dict[str, float] = field(default_factory=dict)
    """Miles on each numbered road, in driving order."""

    @classmethod
    def build(
        cls,
        points: list[Point],
        length_miles: float,
        progress: list[tuple[int, float]],
        road_miles: dict[str, float] | None = None,
    ) -> "Route":
        """Create a route from its points and (point index, driving seconds) pairs."""
        steps = [miles_between(a, b) for a, b in pairwise(points)]
        measured = sum(steps) or 1.0
        # Scale to the provider's length so that every mileage in the app agrees with it.
        scale = length_miles / measured
        miles = list(accumulate((s * scale for s in steps), initial=0.0))
        return cls(
            points=points,
            miles=miles,
            timed_miles=[miles[i] for i, _ in progress],
            timed_seconds=[seconds for _, seconds in progress],
            road_miles=road_miles or {},
        )

    @property
    def length_miles(self) -> float:
        return self.miles[-1]

    @property
    def driving_seconds(self) -> float:
        return self.timed_seconds[-1]

    def point_at(self, mile: float) -> Point:
        i = min(max(bisect_right(self.miles, mile), 1), len(self.miles) - 1)
        span = self.miles[i] - self.miles[i - 1]
        t = min(max((mile - self.miles[i - 1]) / span, 0.0), 1.0) if span else 0.0
        a, b = self.points[i - 1], self.points[i]
        return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)

    def seconds_at(self, mile: float) -> float:
        return interpolate(mile, self.timed_miles, self.timed_seconds)

    def mile_at(self, driving_seconds: float) -> float:
        return interpolate(driving_seconds, self.timed_seconds, self.timed_miles)

    def slice(self, start_mile: float, end_mile: float) -> list[Point]:
        first = bisect_right(self.miles, start_mile)
        last = bisect_right(self.miles, end_mile)
        inner = [
            p
            for p, m in zip(self.points[first:last], self.miles[first:last], strict=True)
            if start_mile < m < end_mile
        ]
        return [self.point_at(start_mile), *inner, self.point_at(end_mile)]

    def cells(self, size_degrees: float = 0.05) -> set[tuple[int, int]]:
        """Grid squares the route passes through, used to compare routes."""
        count = max(ceil(self.length_miles), 1)
        samples = (self.point_at(self.length_miles * i / count) for i in range(count + 1))
        return {(round(lat / size_degrees), round(lon / size_degrees)) for lat, lon in samples}


def overlap(a: Route, b: Route) -> float:
    """Share of the shorter route that also lies on the other one, from 0 to 1."""
    cells_a, cells_b = a.cells(), b.cells()
    return len(cells_a & cells_b) / min(len(cells_a), len(cells_b))


def simplify(points: list[Point], tolerance_degrees: float) -> list[Point]:
    if len(points) < 3:
        return points
    line = LineString(points).simplify(tolerance_degrees, preserve_topology=False)
    return [(lat, lon) for lat, lon in line.coords]


def checkpoint_miles(length_miles: float, interval_miles: int) -> list[float]:
    """Start, every interval, and the destination."""
    count = ceil(length_miles / interval_miles)
    miles = [float(i * interval_miles) for i in range(count)] + [length_miles]
    # Drop a checkpoint that would sit almost on top of the destination.
    if len(miles) > 2 and miles[-1] - miles[-2] < 1:
        del miles[-2]
    return miles


def coverage(miles: list[float]) -> list[tuple[float, float]]:
    """Give each checkpoint the road halfway to its neighbours. The spans add up to the route."""
    middles = [(a + b) / 2 for a, b in pairwise(miles)]
    return list(zip([miles[0], *middles], [*middles, miles[-1]], strict=True))


def road_labels(routes: list[Route], count: int = 3) -> list[list[str]]:
    """Name each route by its longest roads, in driving order.

    When two routes would get the same name, the later one swaps in a road the other lacks.
    """
    labels: list[list[str]] = []
    for route in routes:
        longest = sorted(route.road_miles, key=route.road_miles.__getitem__, reverse=True)
        chosen = set(longest[:count])
        taken = [set(label) for label in labels]
        if chosen in taken:
            others = {road for r in routes if r is not route for road in r.road_miles}
            unique = [road for road in longest[count:] if road not in others]
            if swap := (unique or longest[count:])[:1]:
                chosen = {*longest[: count - 1], *swap}
        labels.append([road for road in route.road_miles if road in chosen])
    return labels
