from datetime import UTC, datetime

import flexpolyline
import pytest
from django.core.cache import cache

from routing.services import here
from routing.services.geo import haversine_mi
from routing.services.here import (
    HereError,
    Place,
    ProviderRoute,
    detour_waypoints,
    fetch_routes,
    is_similar,
    parse_route,
)

DENVER = Place("Denver, CO", 39.7392, -104.9903)
CHICAGO = Place("Chicago, IL", 41.8781, -87.6298)
DEPARTURE = datetime(2026, 12, 5, 14, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()  # fetch_routes caches results; keep tests independent


def make_section(points, spans, length_m, duration_s):
    return {
        "polyline": flexpolyline.encode(points),
        "summary": {"length": length_m, "duration": duration_s},
        "spans": spans,
    }


def straight_route(lat: float, generated=False) -> ProviderRoute:
    points = [(lat, -105.0 + i * 0.5) for i in range(36)]
    return ProviderRoute(points, [(0, 0), (35, 36000)], 900, 36000, generated)


def test_parse_route_builds_time_marks_from_spans():
    raw = {
        "sections": [
            make_section(
                [(40.0, -100.0), (40.0, -99.5), (40.0, -99.0)],
                [
                    {"offset": 0, "duration": 1800, "length": 40000},
                    {"offset": 1, "duration": 1200, "length": 40000},
                ],
                80000,
                3000,
            )
        ]
    }
    route = parse_route(raw)
    assert len(route.points) == 3
    assert route.time_marks == [(0, 0.0), (1, 1800.0), (2, 3000.0)]
    assert route.duration_s == 3000
    assert route.distance_mi == pytest.approx(80000 / 1609.344)


def test_parse_route_offsets_later_sections():
    first = make_section([(40, -100), (40, -99)], [{"offset": 0, "duration": 600}], 1000, 600)
    second = make_section([(40, -99), (40, -98)], [{"offset": 0, "duration": 900}], 1000, 900)
    route = parse_route({"sections": [first, second]})
    assert len(route.points) == 4
    assert route.time_marks[-1] == (3, 1500.0)
    assert route.duration_s == 1500


def test_parse_route_without_spans_falls_back_to_summary():
    section = make_section([(40, -100), (40, -99)], [], 1000, 700)
    route = parse_route({"sections": [section]})
    assert route.time_marks == [(0, 0.0), (1, 700.0)]


def test_detour_waypoints_sit_either_side_of_the_trip():
    waypoints = detour_waypoints(DENVER, CHICAGO)
    assert len(waypoints) == 4
    # Denver -> Chicago runs roughly east, so each pair sits north and south of the trip.
    south, north = sorted(waypoints[:2])
    assert north[0] > 42 and south[0] < 40
    for point in waypoints:
        assert haversine_mi(point, DENVER.latlng) < 900


def test_is_similar():
    assert is_similar(straight_route(40.0), straight_route(40.01))
    assert not is_similar(straight_route(40.0), straight_route(41.0))


def test_fetch_routes_fills_up_with_detours(monkeypatch):
    calls = []

    def fake_request(origin, destination, departure, weight_lb, alternatives=0, via=None):
        calls.append(via)
        if via is None:
            return [straight_route(40.0)]  # provider returns only one route
        return [straight_route(via[0])]

    monkeypatch.setattr(here, "_request_routes", fake_request)
    routes = fetch_routes(DENVER, CHICAGO, DEPARTURE, 30000)
    assert len(routes) == 3
    assert [r.generated for r in routes] == [False, True, True]
    assert calls[0] is None


def test_fetch_routes_skips_duplicate_detours(monkeypatch):
    def fake_request(origin, destination, departure, weight_lb, alternatives=0, via=None):
        return [straight_route(40.0)]  # every detour snaps back to the same road

    monkeypatch.setattr(here, "_request_routes", fake_request)
    assert len(fetch_routes(DENVER, CHICAGO, DEPARTURE, 30000)) == 1


def test_fetch_routes_raises_when_no_route(monkeypatch):
    monkeypatch.setattr(here, "_request_routes", lambda *a, **k: [])
    with pytest.raises(HereError):
        fetch_routes(DENVER, CHICAGO, DEPARTURE, 30000)


def test_parse_route_names_main_highways_by_distance():
    spans = [
        {"offset": 0, "duration": 600, "length": 30000, "routeNumbers": [{"value": "I-76"}]},
        {"offset": 1, "duration": 3000, "length": 90000, "routeNumbers": [{"value": "I-80"}]},
        {"offset": 2, "duration": 60, "length": 1000, "routeNumbers": [{"value": "US-6"}]},
    ]
    section = make_section([(40, -100), (40, -99.5), (40, -99), (40, -98.9)], spans, 121000, 3660)
    assert parse_route({"sections": [section]}).via_roads == ("I-80", "I-76")


def test_fetch_routes_caches_by_trip_and_departure_hour(monkeypatch):
    calls = []

    def fake_request(origin, destination, departure, weight_lb, alternatives=0, via=None):
        calls.append(via)
        return [straight_route(40.0), straight_route(41.0), straight_route(42.0)]

    monkeypatch.setattr(here, "_request_routes", fake_request)
    fetch_routes(DENVER, CHICAGO, DEPARTURE, 30000)
    fetch_routes(DENVER, CHICAGO, DEPARTURE.replace(minute=40), 30000)  # same hour -> cached
    assert len(calls) == 1
    fetch_routes(DENVER, CHICAGO, DEPARTURE, 45000)  # different load -> new request
    assert len(calls) == 2
