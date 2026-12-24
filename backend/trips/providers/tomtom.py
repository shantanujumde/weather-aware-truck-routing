"""TomTom routing and place search."""

import re
from datetime import UTC, datetime, timedelta
from itertools import pairwise

import httpx
from django.conf import settings

from ..errors import TripError
from ..route import METERS_PER_MILE, Point, Route

BASE_URL = "https://api.tomtom.com"
KG_PER_LB = 0.45359237
EMPTY_TRUCK_LB = 35_000
"""TomTom needs the total weight, so this is added to the load."""

_client = httpx.Client(base_url=BASE_URL, timeout=httpx.Timeout(40, connect=8))


def search_places(query: str) -> list[dict]:
    """Return up to 5 US places for the search box."""
    data = _get(
        f"/search/2/geocode/{_path_safe(query)}.json",
        {
            "typeahead": "true",
            "countrySet": "US",
            "limit": 5,
            "language": "en-US",
        },
    )
    return [
        {
            "label": result["address"]["freeformAddress"],
            "lat": result["position"]["lat"],
            "lon": result["position"]["lon"],
        }
        for result in data.get("results", [])
    ]


def find_routes(
    stops: list[Point], departure: datetime, load_lb: float, alternatives: int = 0
) -> list[Route]:
    """Return truck routes through `stops`, best first."""
    params = {
        "travelMode": "truck",
        "vehicleCommercial": "true",
        "vehicleWeight": round((load_lb + EMPTY_TRUCK_LB) * KG_PER_LB),
        "traffic": "true",
        "extendedRouteRepresentation": "travelTime",
        "instructionsType": "coded",
        "maxAlternatives": alternatives,
    }
    # TomTom rejects departure times in the past, and "now" is its default.
    if departure > datetime.now(UTC) + timedelta(minutes=2):
        params["departAt"] = departure.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    locations = ":".join(f"{lat:.6f},{lon:.6f}" for lat, lon in stops)
    data = _get(f"/routing/1/calculateRoute/{locations}/json", params)
    return [_parse_route(route) for route in data.get("routes", [])]


def _parse_route(data: dict) -> Route:
    points = [(p["latitude"], p["longitude"]) for leg in data["legs"] for p in leg["points"]]
    return Route.build(
        points=points,
        length_miles=data["summary"]["lengthInMeters"] / METERS_PER_MILE,
        progress=[(p["pointIndex"], p["travelTimeInSeconds"]) for p in data["progress"]],
        road_miles=_road_miles(data.get("guidance", {}).get("instructions", [])),
    )


def _road_miles(instructions: list[dict]) -> dict[str, float]:
    """Add up the distance on each numbered road, in driving order."""
    miles: dict[str, float] = {}
    for current, following in pairwise(instructions):
        if numbers := current.get("roadNumbers"):
            # "I-80 W" and "I-80 E" are the same road to a reader.
            road = re.sub(r" [NSEW]$", "", numbers[0])
            meters = following["routeOffsetInMeters"] - current["routeOffsetInMeters"]
            miles[road] = miles.get(road, 0) + meters / METERS_PER_MILE
    return miles


def _path_safe(text: str) -> str:
    return "".join(c if c.isalnum() or c in " -.," else " " for c in text).strip()


def _get(path: str, params: dict) -> dict:
    if not settings.TOMTOM_API_KEY:
        raise TripError("not_configured", "The server has no TomTom key.", 503)
    try:
        response = _client.get(path, params={**params, "key": settings.TOMTOM_API_KEY})
    except httpx.HTTPError:
        # Not chained: the original message can contain the request URL and its key.
        raise TripError("map_service_down", "TomTom did not respond. Try again.", 502) from None

    if response.status_code == 400:
        raise TripError(
            "no_route",
            "No truck route was found between these places. Check the origin and destination.",
            422,
        )
    if response.status_code == 429:
        raise TripError("busy", "TomTom is busy. Wait a few seconds and try again.", 503)
    if response.status_code != 200:
        raise TripError(
            "map_service_down", f"TomTom returned an error ({response.status_code}).", 502
        )
    return response.json()
