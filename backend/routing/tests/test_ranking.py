from routing.services.ranking import (
    explain_recommendation,
    rank_routes,
    recommendation_warnings,
    summarize_route,
)
from routing.services.risk import RiskLevel as R


def route(route_id, minutes, low=0, moderate=0, high=0, severe=0, no_travel=0):
    segments = [
        (low, R.LOW),
        (moderate, R.MODERATE),
        (high, R.HIGH),
        (severe, R.SEVERE),
        (no_travel, R.NO_TRAVEL),
    ]
    return summarize_route(route_id, minutes * 60, [s for s in segments if s[0]])


def ids(ranked):
    return [r.route_id for r in ranked]


def test_fewer_severe_miles_beats_faster_route():
    a = route("A", 300, low=200, severe=10)
    b = route("B", 400, low=210)
    assert ids(rank_routes([a, b])) == ["B", "A"]


def test_high_miles_break_severe_tie():
    a = route("A", 300, low=150, high=50)
    b = route("B", 360, low=180, high=20)
    assert ids(rank_routes([a, b])) == ["B", "A"]


def test_average_risk_breaks_high_tie():
    a = route("A", 300, low=100, moderate=100)
    b = route("B", 360, low=180, moderate=20)
    assert ids(rank_routes([a, b])) == ["B", "A"]


def test_travel_time_breaks_full_risk_tie():
    a = route("A", 420, low=300)
    b = route("B", 380, low=300)
    assert ids(rank_routes([a, b])) == ["B", "A"]


def test_no_travel_ranks_below_any_severe_mileage():
    a = route("A", 300, low=100, no_travel=5)
    b = route("B", 500, low=50, severe=50)
    assert ids(rank_routes([a, b])) == ["B", "A"]


def test_full_tie_keeps_provider_order():
    a = route("A", 300, low=100)
    b = route("B", 300, low=100)
    assert ids(rank_routes([a, b])) == ["A", "B"]


def test_average_risk_is_distance_weighted():
    summary = route("A", 60, low=100, high=100)
    assert summary.average_risk == 1.0
    assert summary.distance_mi == 200
    assert summary.max_level == R.HIGH


def test_explanation_names_deciding_criterion():
    ranked = rank_routes([route("A", 300, low=200, severe=42), route("B", 318, low=242)])
    reason = explain_recommendation(ranked)
    assert "Route B has fewer Severe miles" in reason
    assert "0 mi vs 42 mi on Route A" in reason


def test_explanation_for_travel_time_decision():
    ranked = rank_routes([route("A", 420, low=300), route("B", 380, low=300)])
    reason = explain_recommendation(ranked)
    assert reason.startswith("Weather risk is equal; Route B has shorter travel time")
    assert "6 h 20 min vs 7 h 00 min" in reason


def test_warns_when_every_route_has_no_travel():
    ranked = rank_routes(
        [route("A", 300, low=90, no_travel=10), route("B", 300, low=80, no_travel=20)]
    )
    warnings = recommendation_warnings(ranked)
    assert len(warnings) == 1 and "No Travel" in warnings[0]


def test_no_warnings_for_clear_route():
    assert recommendation_warnings(rank_routes([route("A", 300, low=100)])) == []
