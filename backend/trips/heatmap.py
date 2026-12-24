"""Weather over the corridor around the routes, for each hour after departure."""

from datetime import datetime, timedelta
from math import cos, radians, sqrt

from shapely import LineString, contains_xy, prepare, union_all

from .providers.open_meteo import fetch_forecasts
from .risk import assess
from .route import Point

HOURS = 48
HALF_WIDTH_MILES = 30
MAX_POINTS = 120
MILES_PER_DEGREE = 69.0


def corridor_grid(paths: list[list[Point]]) -> tuple[float, float, list[tuple[int, int]], Point]:
    """Cover the corridor with a regular grid of at most MAX_POINTS points.

    Returns the latitude step, longitude step, (row, column) of each point, and the grid origin.
    """
    latitudes = [lat for path in paths for lat, _ in path]
    squeeze = cos(radians((min(latitudes) + max(latitudes)) / 2))
    # Work in miles so that the corridor is equally wide in every direction.
    lines = [
        LineString([(lon * MILES_PER_DEGREE * squeeze, lat * MILES_PER_DEGREE) for lat, lon in p])
        for p in paths
    ]
    area = union_all([line.buffer(HALF_WIDTH_MILES) for line in lines]).area
    spacing = max(sqrt(area / MAX_POINTS), 8.0)

    while True:
        # The extra margin gives every pixel in the corridor a grid point on each side.
        shape = union_all([line.buffer(HALF_WIDTH_MILES + spacing * 0.5) for line in lines])
        prepare(shape)
        west, south, east, north = shape.bounds
        cells = [
            (row, column)
            for row in range(int((north - south) / spacing) + 2)
            for column in range(int((east - west) / spacing) + 2)
            if contains_xy(shape, west + column * spacing, south + row * spacing)
        ]
        if len(cells) <= MAX_POINTS:
            break
        spacing *= 1.08

    lat_step = spacing / MILES_PER_DEGREE
    lon_step = lat_step / squeeze
    start = (south / MILES_PER_DEGREE, west / MILES_PER_DEGREE / squeeze)
    return lat_step, lon_step, cells, start


def build_heatmap(paths: list[list[Point]], departure: datetime, load_lb: float) -> dict:
    lat_step, lon_step, cells, start = corridor_grid(paths)
    points = [(start[0] + row * lat_step, start[1] + column * lon_step) for row, column in cells]
    moments = [departure + timedelta(hours=h) for h in range(HOURS + 1)]
    forecasts = fetch_forecasts(points, moments[0], moments[-1])

    layers: dict[str, list[list[float | None]]] = {"risk": [], "wind": [], "rain": [], "snow": []}
    for moment in moments:
        hour = [forecast.at(moment) for forecast in forecasts]
        layers["risk"].append([assess(w, load_lb).level for w in hour])
        layers["wind"].append([w and _rounded(w.gust_mph, 1) for w in hour])
        layers["rain"].append([w and _rounded(w.rain_in_hr, 3) for w in hour])
        layers["snow"].append([w and _rounded(w.snow_in_hr, 2) for w in hour])

    return {
        "departure": departure.isoformat(),
        "half_width_miles": HALF_WIDTH_MILES,
        "grid": {
            "south": start[0],
            "west": start[1],
            "lat_step": lat_step,
            "lon_step": lon_step,
            "cells": cells,
        },
        "layers": layers,
    }


def _rounded(value: float | None, digits: int) -> float | None:
    return None if value is None else round(value, digits)
