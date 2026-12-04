from datetime import timedelta

import pytest
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient

from routing.services import here, weather
from routing.services.here import HereError, Place, ProviderRoute
from routing.services.weather import HourlySeries

HOURS = weather.WINDOW_HOURS + 1


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def fake_providers(monkeypatch):
    points = [(40.0, -100.0 + i * 0.05) for i in range(41)]
    route = ProviderRoute(points, [(0, 0.0), (40, 7200.0)], 105.0, 7200.0, via_roads=("I-80",))
    monkeypatch.setattr(here, "fetch_routes", lambda *args: [route])

    def fake_forecasts(points, start, max_locations=weather.MAX_LOCATIONS):
        calm = (0.0,) * HOURS
        series = HourlySeries(start, (30.0,) * HOURS, (40.0,) * HOURS, calm, calm)
        return weather.Forecasts(0.1, {weather.snap(p): series for p in points})

    monkeypatch.setattr(weather, "fetch_forecasts", fake_forecasts)


def payload(**overrides):
    body = {
        "origin": {"label": "Origin", "lat": 40.0, "lng": -100.0},
        "destination": {"label": "Destination", "lat": 40.0, "lng": -98.0},
        "departure": (timezone.now() + timedelta(hours=2)).isoformat(),
        "weight_lb": 35000,
        "interval_mi": 25,
    }
    body.update(overrides)
    return body


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_plan_returns_contract_shape(client, fake_providers):
    response = client.post("/api/plan", payload(), format="json")
    assert response.status_code == 200
    body = response.json()
    assert body["recommended_route_id"] == "A"
    route = body["routes"][0]
    assert route["via"] == ["I-80"]
    assert route["max_risk"] == "MODERATE"  # 30 mph wind
    assert set(route["risk_miles"]) == {"LOW", "MODERATE", "HIGH", "SEVERE", "NO_TRAVEL"}
    assert route["geometry"][0] == [-100.0, 40.0]  # [lng, lat]
    checkpoint = route["checkpoints"][1]
    assert checkpoint["mile"] == 25.0
    assert checkpoint["drivers"] == ["wind"]
    assert set(checkpoint["weather"]) == {"wind_mph", "gust_mph", "rain_in_hr", "snow_in_hr"}


@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"interval_mi": 30}, "interval_mi"),
        ({"weight_lb": 0}, "weight_lb"),
        ({"departure": (timezone.now() - timedelta(days=1)).isoformat()}, "past"),
        ({"departure": (timezone.now() + timedelta(days=9)).isoformat()}, "7 days"),
        ({"destination": {"label": "Same", "lat": 40.0, "lng": -100.0}}, "different"),
    ],
)
def test_plan_validation_errors(client, overrides, message):
    response = client.post("/api/plan", payload(**overrides), format="json")
    assert response.status_code == 400
    assert message in response.json()["detail"]


def test_plan_reports_provider_failures_as_502(client, monkeypatch):
    def failing(*args):
        raise HereError("No truck route found between these locations.")

    monkeypatch.setattr(here, "fetch_routes", failing)
    response = client.post("/api/plan", payload(), format="json")
    assert response.status_code == 502
    assert response.json()["detail"] == "No truck route found between these locations."


def test_autosuggest_ignores_short_queries(client, monkeypatch):
    monkeypatch.setattr(here, "autosuggest", lambda q: pytest.fail("should not call HERE"))
    assert client.get("/api/autosuggest?q=d").json() == {"results": []}


def test_autosuggest_returns_and_caches_places(client, monkeypatch):
    calls = []

    def fake_autosuggest(query):
        calls.append(query)
        return [Place("Denver, CO, United States", 39.74, -104.99)]

    monkeypatch.setattr(here, "autosuggest", fake_autosuggest)
    first = client.get("/api/autosuggest?q=Denver").json()
    second = client.get("/api/autosuggest?q=denver").json()
    assert (
        first
        == second
        == {"results": [{"label": "Denver, CO, United States", "lat": 39.74, "lng": -104.99}]}
    )
    assert calls == ["Denver"]


def heatmap_payload(**overrides):
    body = {
        "departure": (timezone.now() + timedelta(hours=2)).isoformat(),
        "weight_lb": 35000,
        "routes": [[[-100.0, 40.0], [-98.5, 40.0], [-97.0, 40.0]]],
    }
    body.update(overrides)
    return body


def test_heatmap_returns_contract_shape(client, fake_providers):
    response = client.post("/api/heatmap", heatmap_payload(), format="json")
    assert response.status_code == 200
    body = response.json()
    assert body["hours"] == 49
    assert body["cell_degrees"] == 0.4
    cells = body["cells"]
    assert cells and all(-101 < lng < -96 and 39 < lat < 41 for lng, lat in cells)  # [lng, lat]
    for key in ("risk", "wind_mph", "rain_in_hr", "snow_in_hr"):
        assert len(body[key]) == 49
        assert all(len(row) == len(cells) for row in body[key])
    assert body["risk"][0][0] == 1  # 30 mph wind -> Moderate


@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"routes": []}, "routes"),
        ({"routes": [[[-100.0, 40.0]]] * 4}, "routes"),
        ({"routes": [[[-100.0, 40.0], [-98.0, 95.0]]]}, "[lng, lat]"),
        ({"departure": (timezone.now() - timedelta(days=1)).isoformat()}, "past"),
    ],
)
def test_heatmap_validation_errors(client, overrides, message):
    response = client.post("/api/heatmap", heatmap_payload(**overrides), format="json")
    assert response.status_code == 400
    assert message in response.json()["detail"]


def test_large_responses_are_gzipped(client, fake_providers):
    response = client.post(
        "/api/heatmap", heatmap_payload(), format="json", HTTP_ACCEPT_ENCODING="gzip"
    )
    assert response.status_code == 200
    assert response["Content-Encoding"] == "gzip"
