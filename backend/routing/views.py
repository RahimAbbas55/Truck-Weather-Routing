"""HTTP endpoints for the routing API. Business logic lives in routing/services."""

import logging
import time
from dataclasses import asdict

from django.core.cache import cache
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import (
    HeatmapRequestSerializer,
    PlanRequestSerializer,
    first_error,
    serialize_heatmap,
    serialize_plan,
)
from .services import here
from .services.heatmap import build_heatmap
from .services.here import HereError
from .services.planner import plan_trip
from .services.weather import WeatherError

logger = logging.getLogger(__name__)
AUTOSUGGEST_MIN_CHARS = 2
AUTOSUGGEST_CACHE_SECONDS = 60 * 60 * 24  # place names don't change


class HealthView(APIView):
    def get(self, request):
        return Response({"status": "ok"})


class AutosuggestView(APIView):
    """GET /api/autosuggest?q=denv -> {"results": [{label, lat, lng}, ...]}"""

    def get(self, request):
        query = request.query_params.get("q", "").strip()
        if len(query) < AUTOSUGGEST_MIN_CHARS:
            return Response({"results": []})

        cache_key = f"suggest:{query.lower()}"
        results = cache.get(cache_key)
        if results is None:
            try:
                results = [asdict(place) for place in here.autosuggest(query)]
            except HereError as exc:
                return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
            cache.set(cache_key, results, AUTOSUGGEST_CACHE_SECONDS)
        return Response({"results": results})


class PlanView(APIView):
    """POST /api/plan -> three ranked routes with checkpoints, risk and a recommendation."""

    def post(self, request):
        serializer = PlanRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"detail": first_error(serializer.errors), "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        started = time.perf_counter()
        try:
            plan = plan_trip(serializer.to_trip_request())
        except (HereError, WeatherError) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        logger.info("Planned trip in %.2fs", time.perf_counter() - started)
        return Response(serialize_plan(plan))
    
class HeatmapView(APIView):
    """POST /api/heatmap -> corridor risk grid for every hour 0-48 after departure."""

    def post(self, request):
        serializer = HeatmapRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"detail": first_error(serializer.errors), "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        started = time.perf_counter()
        data = serializer.validated_data
        try:
            heatmap = build_heatmap(
                serializer.routes_latlng(), data["departure"], data["weight_lb"]
            )
        except WeatherError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        logger.info(
            "Built heatmap (%d cells x %d hours) in %.2fs",
            len(heatmap.cells),
            len(heatmap.risk),
            time.perf_counter() - started,
        )
        return Response(serialize_heatmap(heatmap))
