"""
Trip planner: ties routing, checkpoints, weather, risk and ranking together.

    HERE routes -> checkpoints with ETAs -> one batched forecast lookup
    -> risk per checkpoint -> route summaries -> ranking + explanation
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from . import here, weather
from .checkpoints import CheckpointSample, sample_checkpoints
from .geo import LatLng, simplify
from .here import Place, ProviderRoute
from .ranking import (
    RouteRiskSummary,
    explain_recommendation,
    rank_routes,
    recommendation_warnings,
    summarize_route,
)
from .risk import RiskAssessment, assess
from .weather import WeatherReading

ROUTE_IDS = ("A", "B", "C")


@dataclass(frozen=True)
class TripRequest:
    origin: Place
    destination: Place
    departure: datetime  # timezone-aware
    weight_lb: float
    interval_mi: int


@dataclass(frozen=True)
class CheckpointResult:
    sample: CheckpointSample
    reading: WeatherReading
    assessment: RiskAssessment


@dataclass(frozen=True)
class RouteResult:
    id: str
    rank: int
    route: ProviderRoute
    geometry: list[LatLng]  # simplified for the map
    checkpoints: list[CheckpointResult]
    summary: RouteRiskSummary
    departure: datetime
    arrival: datetime


@dataclass(frozen=True)
class TripPlan:
    routes: list[RouteResult]  # best first
    recommended_route_id: str
    recommendation_reason: str
    warnings: list[str]


def plan_trip(request: TripRequest) -> TripPlan:
    provider_routes = here.fetch_routes(
        request.origin, request.destination, request.departure, request.weight_lb
    )
    samples_by_route = [
        sample_checkpoints(route, request.departure, request.interval_mi)
        for route in provider_routes
    ]

    # One batched lookup for every checkpoint on every route.
    start = weather.window_start(request.departure)
    forecasts = weather.fetch_forecasts(
        (sample.position for samples in samples_by_route for sample in samples), start
    )

    unranked = []
    for route_id, route, samples in zip(ROUTE_IDS, provider_routes, samples_by_route):
        checkpoints = []
        for sample in samples:
            reading = forecasts[weather.snap(sample.position)].at(sample.eta)
            checkpoints.append(
                CheckpointResult(sample, reading, assess(reading.as_sample(), request.weight_lb))
            )
        summary = summarize_route(
            route_id,
            route.duration_s,
            ((c.sample.segment_miles, c.assessment.level) for c in checkpoints),
        )
        unranked.append((route_id, route, checkpoints, summary))

    ranked_summaries = rank_routes(summary for *_, summary in unranked)
    rank_of = {summary.route_id: rank for rank, summary in enumerate(ranked_summaries, start=1)}

    results = sorted(
        (
            RouteResult(
                id=route_id,
                rank=rank_of[route_id],
                route=route,
                geometry=simplify(route.points),
                checkpoints=checkpoints,
                summary=summary,
                departure=request.departure,
                arrival=request.departure + timedelta(seconds=route.duration_s),
            )
            for route_id, route, checkpoints, summary in unranked
        ),
        key=lambda result: result.rank,
    )

    warnings = recommendation_warnings(ranked_summaries)
    forecast_end = start + timedelta(hours=weather.WINDOW_HOURS)
    if any(result.arrival > forecast_end for result in results):
        warnings.append(
            f"Parts of this trip are more than {weather.WINDOW_HOURS} hours out; "
            "the last available forecast hour is used for them."
        )

    return TripPlan(
        routes=results,
        recommended_route_id=ranked_summaries[0].route_id,
        recommendation_reason=explain_recommendation(ranked_summaries),
        warnings=warnings,
    )
