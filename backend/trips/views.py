from rest_framework.decorators import api_view, throttle_classes
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import exception_handler as default_handler

from .errors import TripError
from .heatmap import build_heatmap
from .planner import plan_trip
from .providers import tomtom
from .serializers import HeatmapSerializer, TripSerializer


class PlacesThrottle(AnonRateThrottle):
    scope = "places"


class PlanThrottle(AnonRateThrottle):
    scope = "plan"


class HeatmapThrottle(AnonRateThrottle):
    scope = "heatmap"


@api_view(["GET"])
def health(request):
    return Response({"status": "ok"})


@api_view(["GET"])
@throttle_classes([PlacesThrottle])
def places(request):
    query = request.query_params.get("q", "").strip()[:120]
    return Response({"results": tomtom.search_places(query) if len(query) >= 2 else []})


@api_view(["POST"])
@throttle_classes([PlanThrottle])
def plan(request):
    serializer = TripSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    return Response(plan_trip(serializer.validated_data["trip"]))


@api_view(["POST"])
@throttle_classes([HeatmapThrottle])
def heatmap(request):
    serializer = HeatmapSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    paths = [[(lat, lon) for lon, lat in path] for path in data["paths"]]
    return Response(build_heatmap(paths, data["departure"], data["load_lb"]))


def exception_handler(error, context):
    """Return every error as {"error": {"code", "message"}}."""
    if isinstance(error, TripError):
        return Response(
            {"error": {"code": error.code, "message": error.message}}, status=error.status
        )
    response = default_handler(error, context)
    if response is not None:
        code = "invalid" if isinstance(error, ValidationError) else "request_failed"
        response.data = {"error": {"code": code, "message": _message(error)}}
    return response


def _message(error) -> str:
    if isinstance(error, ValidationError):
        detail, field = error.detail, None
        while isinstance(detail, dict | list):
            if isinstance(detail, dict):
                field, detail = next(iter(detail.items()))
            else:
                detail = next(item for item in detail if item)
        return str(detail) if field in (None, "non_field_errors") else f"{field}: {detail}"
    if isinstance(error, APIException):
        return str(error.detail)
    return "The request could not be handled."
