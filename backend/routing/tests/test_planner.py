from datetime import UTC, datetime, timedelta

import pytest

from routing.services import here, weather
from routing.services.here import Place, ProviderRoute
from routing.services.planner import TripRequest, plan_trip
from routing.services.risk import RiskLevel
from routing.services.weather import HourlySeries

DEPARTURE = datetime(2026, 12, 5, 14, 0, tzinfo=UTC)
HOURS = weather.WINDOW_HOURS + 1


def straight_route(lat: float, hours: float) -> ProviderRoute:
    points = [(lat, -100.0 + i * 0.05) for i in range(41)]  # ~105 miles east
    return ProviderRoute(points, [(0, 0.0), (40, hours * 3600)], 105.0, hours * 3600)


def constant_series(wind_mph: float) -> HourlySeries:
    calm = (0.0,) * HOURS
    return HourlySeries(
        weather.window_start(DEPARTURE), (wind_mph,) * HOURS, (wind_mph,) * HOURS, calm, calm
    )


@pytest.fixture
def fake_providers(monkeypatch):
    """Route A (fast) runs through 50 mph wind at 40N; route B (slower) is calm at 41N."""
    routes = [straight_route(40.0, hours=2), straight_route(41.0, hours=3)]
    monkeypatch.setattr(here, "fetch_routes", lambda *args: routes)

    def fake_forecasts(points, start, max_locations=weather.MAX_LOCATIONS):
        series = {weather.snap(p): constant_series(50 if p[0] < 40.5 else 5) for p in points}
        return weather.Forecasts(0.1, series)

    monkeypatch.setattr(weather, "fetch_forecasts", fake_forecasts)
    return routes


def request(weight_lb=35_000) -> TripRequest:
    return TripRequest(
        origin=Place("Origin", 40.0, -100.0),
        destination=Place("Destination", 40.0, -98.0),
        departure=DEPARTURE,
        weight_lb=weight_lb,
        interval_mi=25,
    )


def test_recommends_the_safer_route_over_the_faster_one(fake_providers):
    plan = plan_trip(request())
    assert plan.recommended_route_id == "B"
    assert [r.id for r in plan.routes] == ["B", "A"]
    assert [r.rank for r in plan.routes] == [1, 2]
    assert "Route B has fewer No Travel miles" in plan.recommendation_reason


def test_load_rules_flow_through_to_checkpoints(fake_providers):
    heavy = {r.id: r for r in plan_trip(request(weight_lb=35_000)).routes}["A"]
    light = {r.id: r for r in plan_trip(request(weight_lb=20_000)).routes}["A"]
    assert heavy.summary.max_level == RiskLevel.NO_TRAVEL  # 45-54 mph + > 30,000 lb
    assert light.summary.max_level == RiskLevel.SEVERE
    assert all(c.assessment.load_adjusted for c in heavy.checkpoints)


def test_risk_miles_cover_each_route_and_times_are_consistent(fake_providers):
    for result in plan_trip(request()).routes:
        assert sum(result.summary.miles_by_level.values()) == pytest.approx(
            result.route.distance_mi
        )
        assert result.arrival - result.departure == timedelta(seconds=result.route.duration_s)
        assert result.checkpoints[0].sample.eta == DEPARTURE
        assert len(result.geometry) <= len(result.route.points)


def test_warns_when_every_route_is_no_travel(monkeypatch, fake_providers):
    monkeypatch.setattr(
        weather,
        "fetch_forecasts",
        lambda points, start, max_locations=0: weather.Forecasts(
            0.1, {weather.snap(p): constant_series(60) for p in points}
        ),
    )
    plan = plan_trip(request())
    assert any("No Travel" in w for w in plan.warnings)


def test_warns_when_trip_outlasts_the_forecast(monkeypatch, fake_providers):
    long_haul = straight_route(41.0, hours=weather.WINDOW_HOURS + 5)
    monkeypatch.setattr(here, "fetch_routes", lambda *args: [long_haul])
    plan = plan_trip(request())
    assert any("forecast hour" in w for w in plan.warnings)
