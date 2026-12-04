"""
Route recommendation.
Routes are ranked lexicographically by the brief's priorities:
    1. fewest Severe miles
    2. fewest High miles
    3. lowest average risk
    4. shortest travel time
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass

from .risk import RiskLevel


@dataclass(frozen=True)
class RouteRiskSummary:
    route_id: str
    duration_s: float
    distance_mi: float
    miles_by_level: dict[RiskLevel, float]
    average_risk: float  # distance-weighted, 0 (Low) to 4 (No Travel)

    def miles(self, level: RiskLevel) -> float:
        return self.miles_by_level.get(level, 0.0)

    @property
    def max_level(self) -> RiskLevel:
        present = [level for level, miles in self.miles_by_level.items() if miles > 0]
        return max(present, default=RiskLevel.LOW)


# Aggregate (miles, risk level) segments into a route-level summary.
def summarize_route(
    route_id: str,
    duration_s: float,
    segments: Iterable[tuple[float, RiskLevel]],
) -> RouteRiskSummary:

    miles_by_level = {level: 0.0 for level in RiskLevel}
    total_miles = 0.0
    weighted_risk = 0.0
    for miles, level in segments:
        miles_by_level[level] += miles
        total_miles += miles
        weighted_risk += miles * int(level)
    average = weighted_risk / total_miles if total_miles else 0.0
    return RouteRiskSummary(route_id, duration_s, total_miles, miles_by_level, average)


def _format_miles(value: float) -> str:
    return f"{value:,.1f}".rstrip("0").rstrip(".") + " mi"


def _format_minutes(value: float) -> str:
    hours, minutes = divmod(int(value), 60)
    return f"{hours} h {minutes:02d} min" if hours else f"{minutes} min"


@dataclass(frozen=True)
class Criterion:
    comparative: str  # e.g. "fewer Severe miles"
    value: Callable[[RouteRiskSummary], float]
    fmt: Callable[[float], str]


def _miles_criterion(level: RiskLevel) -> Criterion:
    return Criterion(
        comparative=f"fewer {level.label} miles",
        value=lambda s: round(s.miles(level), 1),
        fmt=_format_miles,
    )


CRITERIA: tuple[Criterion, ...] = (
    _miles_criterion(RiskLevel.NO_TRAVEL),
    _miles_criterion(RiskLevel.SEVERE),
    _miles_criterion(RiskLevel.HIGH),
    Criterion("lower average risk", lambda s: round(s.average_risk, 2), lambda v: f"{v:.2f}"),
    Criterion("shorter travel time", lambda s: round(s.duration_s / 60), _format_minutes),
)
TRAVEL_TIME_INDEX = len(CRITERIA) - 1


def sort_key(summary: RouteRiskSummary) -> tuple[float, ...]:
    return tuple(criterion.value(summary) for criterion in CRITERIA)


def rank_routes(summaries: Iterable[RouteRiskSummary]) -> list[RouteRiskSummary]:
    """Best route first. Full ties keep the provider's original order (stable sort)."""
    return sorted(summaries, key=sort_key)


def explain_recommendation(ranked: Sequence[RouteRiskSummary]) -> str:
    """One sentence on why the top route beat the runner-up."""
    if not ranked:
        return "No routes available."
    best = ranked[0]
    if len(ranked) == 1:
        return f"Route {best.route_id} is the only available route."

    runner_up = ranked[1]
    for index, criterion in enumerate(CRITERIA):
        best_value, other_value = criterion.value(best), criterion.value(runner_up)
        if best_value != other_value:
            prefix = "Weather risk is equal; " if index == TRAVEL_TIME_INDEX else ""
            return (
                f"{prefix}Route {best.route_id} has {criterion.comparative} "
                f"({criterion.fmt(best_value)} vs {criterion.fmt(other_value)} "
                f"on Route {runner_up.route_id})."
            )
    return (
        f"Routes {best.route_id} and {runner_up.route_id} are equivalent on risk and "
        f"travel time; Route {best.route_id} is listed first by the routing provider."
    )


# Warnings the driver should see even on the recommended route.
def recommendation_warnings(ranked: Sequence[RouteRiskSummary]) -> list[str]:
    if not ranked:
        return []
    best = ranked[0]
    if best.miles(RiskLevel.NO_TRAVEL) > 0:
        return [
            "Every route crosses No Travel conditions "
            f"({_format_miles(best.miles(RiskLevel.NO_TRAVEL))} on the best option). "
            "Consider delaying departure."
        ]
    if best.miles(RiskLevel.SEVERE) > 0:
        return [
            f"The recommended route still has {_format_miles(best.miles(RiskLevel.SEVERE))} "
            "of Severe conditions."
        ]
    return []
