"""
- Request validation and response shaping for the routing API.
"""

from __future__ import annotations

from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from .services.geo import LatLng, haversine_mi
from .services.here import Place
from .services.planner import CheckpointResult, RouteResult, TripPlan, TripRequest
from .services.risk import RiskLevel

MAX_DEPARTURE_AHEAD = timedelta(days=7)
DEPARTURE_GRACE = timedelta(hours=1)  # allow "now" even if the form sat open a while
MAX_WEIGHT_LB = 150_000  # well above the 80,000 lb US federal limit, to allow permitted loads


class PlaceSerializer(serializers.Serializer):
    label = serializers.CharField(max_length=300)
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lng = serializers.FloatField(min_value=-180, max_value=180)


class PlanRequestSerializer(serializers.Serializer):
    origin = PlaceSerializer()
    destination = PlaceSerializer()
    departure = serializers.DateTimeField()
    weight_lb = serializers.FloatField(min_value=1, max_value=MAX_WEIGHT_LB)
    interval_mi = serializers.ChoiceField(choices=[10, 25, 50])

    def validate_departure(self, value):
        now = timezone.now()
        if value < now - DEPARTURE_GRACE:
            raise serializers.ValidationError("Departure time is in the past.")
        if value > now + MAX_DEPARTURE_AHEAD:
            raise serializers.ValidationError(
                "Departure must be within the next 7 days (forecast range)."
            )
        return value

    def validate(self, data):
        origin, destination = data["origin"], data["destination"]
        if (
            haversine_mi((origin["lat"], origin["lng"]), (destination["lat"], destination["lng"]))
            < 1
        ):
            raise serializers.ValidationError("Origin and destination must be different places.")
        return data

    def to_trip_request(self) -> TripRequest:
        data = self.validated_data
        return TripRequest(
            origin=Place(**data["origin"]),
            destination=Place(**data["destination"]),
            departure=data["departure"],
            weight_lb=data["weight_lb"],
            interval_mi=int(data["interval_mi"]),
        )


def first_error(errors) -> str:
    """The first human-readable message from a (possibly nested) DRF error structure."""
    if isinstance(errors, dict):
        key, value = next(iter(errors.items()))
        message = first_error(value)
        return message if key in ("non_field_errors",) else f"{key}: {message}"
    if isinstance(errors, list) and errors:
        return first_error(errors[0])
    return str(errors)


# --- Response shaping ---
def _lnglat(point: LatLng) -> list[float]:
    return [round(point[1], 5), round(point[0], 5)]


def _checkpoint(result: CheckpointResult) -> dict:
    sample, reading, assessment = result.sample, result.reading, result.assessment
    return {
        "index": sample.index,
        "mile": round(sample.mile, 1),
        "position": _lnglat(sample.position),
        "eta": sample.eta.isoformat(),
        "weather": {
            "wind_mph": round(reading.wind_mph, 1),
            "gust_mph": round(reading.gust_mph, 1),
            "rain_in_hr": round(reading.rain_in_hr, 3),
            "snow_in_hr": round(reading.snow_in_hr, 3),
        },
        "risk": assessment.level.name,
        "drivers": list(assessment.drivers),
        "load_adjusted": assessment.load_adjusted,
    }


def _route(result: RouteResult) -> dict:
    summary = result.summary
    return {
        "id": result.id,
        "rank": result.rank,
        "via": list(result.route.via_roads),
        "distance_mi": round(summary.distance_mi, 1),
        "duration_s": round(result.route.duration_s),
        "departure": result.departure.isoformat(),
        "arrival": result.arrival.isoformat(),
        "geometry": [_lnglat(point) for point in result.geometry],
        "checkpoints": [_checkpoint(c) for c in result.checkpoints],
        "risk_miles": {level.name: round(summary.miles(level), 1) for level in RiskLevel},
        "average_risk": round(summary.average_risk, 3),
        "max_risk": summary.max_level.name,
        "is_generated": result.route.generated,
    }


def serialize_plan(plan: TripPlan) -> dict:
    return {
        "routes": [_route(route) for route in plan.routes],
        "recommended_route_id": plan.recommended_route_id,
        "recommendation_reason": plan.recommendation_reason,
        "warnings": plan.warnings,
    }
