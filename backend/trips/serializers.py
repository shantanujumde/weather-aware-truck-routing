from datetime import UTC, datetime, timedelta

from rest_framework import serializers

from .planner import Trip, local_departure
from .providers.open_meteo import FORECAST_DAYS

MAX_LOAD_LB = 60_000
MAX_DEPARTURE_DAYS = FORECAST_DAYS - 2
"""Leaves room for the 48-hour slider inside the forecast."""


class PlaceSerializer(serializers.Serializer):
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lon = serializers.FloatField(min_value=-180, max_value=180)


class TripSerializer(serializers.Serializer):
    origin = PlaceSerializer()
    destination = PlaceSerializer()
    departure = serializers.CharField(allow_null=True, default=None)
    """Local time at the origin, such as 2026-12-25T08:00. Null means now."""
    load_lb = serializers.FloatField(min_value=0, max_value=MAX_LOAD_LB)
    interval_miles = serializers.ChoiceField(choices=[10, 25, 50], default=25)
    include_rest = serializers.BooleanField(default=True)

    def validate_departure(self, value: str | None) -> datetime | None:
        if value is None:
            return None
        try:
            return datetime.fromisoformat(value).replace(tzinfo=None)
        except ValueError:
            raise serializers.ValidationError("Enter a valid departure date and time.") from None

    def validate(self, data: dict) -> dict:
        origin = (data["origin"]["lat"], data["origin"]["lon"])
        destination = (data["destination"]["lat"], data["destination"]["lon"])
        if max(abs(origin[0] - destination[0]), abs(origin[1] - destination[1])) < 0.01:
            raise serializers.ValidationError("Origin and destination must be different places.")

        now = datetime.now(UTC)
        naive = data["departure"]
        departure = now if naive is None else local_departure(naive, origin).astimezone(UTC)
        # A time picked a few minutes ago is still "now" by the time the form is sent.
        if departure < now - timedelta(minutes=15):
            raise serializers.ValidationError("Departure is in the past. Choose a later time.")
        if departure > now + timedelta(days=MAX_DEPARTURE_DAYS):
            raise serializers.ValidationError(
                f"Choose a departure within {MAX_DEPARTURE_DAYS} days. "
                "Forecasts do not reach further."
            )
        trip = Trip(
            origin=origin,
            destination=destination,
            departure=max(departure, now).replace(microsecond=0),
            load_lb=data["load_lb"],
            interval_miles=data["interval_miles"],
            include_rest=data["include_rest"],
        )
        return {"trip": trip}


class HeatmapSerializer(serializers.Serializer):
    departure = serializers.DateTimeField(default_timezone=UTC)
    load_lb = serializers.FloatField(min_value=0, max_value=MAX_LOAD_LB)
    paths = serializers.ListField(
        child=serializers.ListField(
            child=serializers.ListField(
                child=serializers.FloatField(min_value=-180, max_value=180),
                min_length=2,
                max_length=2,
            ),
            min_length=2,
            max_length=3000,
        ),
        min_length=1,
        max_length=3,
    )
    """The `corridor` of each route, as [lon, lat] pairs."""
