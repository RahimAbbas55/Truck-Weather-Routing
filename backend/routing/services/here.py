"""
HERE API client: address suggestions, geocoding and truck routing.
Documentation:
  Routing: https://www.here.com/docs/bundle/routing-api-v8-api-reference
  Autosuggest: https://www.here.com/docs/bundle/geocoding-and-search-api-v7-api-reference
"""

from __future__ import annotations
import logging
import requests
import flexpolyline
from datetime import datetime, timezone
from collections import Counter
from django.conf import settings
from django.core.cache import cache
from dataclasses import dataclass, replace

from .geo import (
    METERS_PER_MILE,
    LatLng,
    bearing_deg,
    cumulative_miles,
    destination_point,
    haversine_mi,
    point_at_mile,
)

logger = logging.getLogger(__name__)

ROUTING_URL = "https://router.hereapi.com/v8/routes"
AUTOSUGGEST_URL = "https://autosuggest.search.hereapi.com/v1/autosuggest"
GEOCODE_URL = "https://geocode.search.hereapi.com/v1/geocode"

US_CENTER = "39.8283,-98.5795"  # biases suggestions towards the contiguous US
KG_PER_LB = 0.45359237
ROUTE_COUNT = 3
ROUTE_CACHE_SECONDS = 15 * 60

_session = requests.Session()


class HereError(Exception):
    """A HERE request failed in a way the user should be told about."""


@dataclass(frozen=True)
class Place:
    label: str
    lat: float
    lng: float

    @property
    def latlng(self) -> LatLng:
        return (self.lat, self.lng)

# A route as returned by HERE, normalised for the rest of the app.
@dataclass(frozen=True)
class ProviderRoute:
    points: list[LatLng]
    time_marks: list[tuple[int, float]]
    distance_mi: float
    duration_s: float
    generated: bool = False  # True if built via a detour waypoint (see fetch_routes)
    via_roads: tuple[str, ...] = () 


# --- HTTP --- 
def _get(url: str, params: dict) -> dict:
    if not settings.HERE_API_KEY:
        raise HereError("HERE_API_KEY is not configured on the server.")
    try:
        response = _session.get(
            url,
            params={**params, "apiKey": settings.HERE_API_KEY},
            timeout=settings.HTTP_TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        logger.warning("HERE request failed: %s", exc)
        raise HereError("Could not reach the routing service. Please try again.") from exc

    if response.status_code in (401, 403):
        raise HereError("The routing service rejected the API key.")
    if response.status_code == 429:
        raise HereError("Routing service rate limit reached. Please wait a moment and retry.")
    if not response.ok:
        logger.warning("HERE %s returned %s: %s", url, response.status_code, response.text[:500])
        raise HereError("The routing service could not handle this request.")
    return response.json()


# --- Geocoding ---

def autosuggest(query: str, limit: int = 6) -> list[Place]:
    """Address/place suggestions for a partially typed query (US only)."""
    data = _get(
        AUTOSUGGEST_URL,
        {"q": query, "at": US_CENTER, "in": "countryCode:USA", "limit": limit},
    )
    places = []
    for item in data.get("items", []):
        position = item.get("position")  # category/chain suggestions have no position
        if position:
            label = item.get("address", {}).get("label") or item.get("title", "")
            places.append(Place(label, position["lat"], position["lng"]))
    return places

def geocode(query: str) -> Place:
    """Resolve free text to a single place (US only)."""
    data = _get(GEOCODE_URL, {"q": query, "in": "countryCode:USA", "limit": 1})
    items = data.get("items", [])
    if not items:
        raise HereError(f'Could not find a location for "{query}".')
    item = items[0]
    return Place(item["address"]["label"], item["position"]["lat"], item["position"]["lng"])


# --- Routing ----
def parse_route(raw: dict) -> ProviderRoute:
    """Flatten a HERE route (one or more sections) into a single line with time marks."""
    points: list[LatLng] = []
    time_marks: list[tuple[int, float]] = []
    road_lengths: Counter[str] = Counter()
    elapsed_s = 0.0
    length_m = 0.0

    for section in raw["sections"]:
        section_points = [(p[0], p[1]) for p in flexpolyline.decode(section["polyline"])]
        base = len(points)
        points.extend(section_points)
        summary = section["summary"]
        length_m += summary["length"]

        spans = section.get("spans") or []
        if spans:
            for span in spans:
                time_marks.append((base + span["offset"], elapsed_s))
                elapsed_s += span["duration"]
                for road in span.get("routeNumbers", []):
                    road_lengths[road["value"]] += span.get("length", 0)
        else:  # no span data: fall back to a linear estimate over the section
            time_marks.append((base, elapsed_s))
            elapsed_s += summary["duration"]
        time_marks.append((base + len(section_points) - 1, elapsed_s))

    return ProviderRoute(
        points=points,
        time_marks=time_marks,
        distance_mi=length_m / METERS_PER_MILE,
        duration_s=elapsed_s,
        via_roads=tuple(road for road, _ in road_lengths.most_common(2)),
    )
    

def _request_routes(
    origin: Place,
    destination: Place,
    departure: datetime,
    weight_lb: float,
    alternatives: int = 0,
    via: LatLng | None = None,
) -> list[ProviderRoute]:
    params = {
        "transportMode": "truck",
        "origin": f"{origin.lat},{origin.lng}",
        "destination": f"{destination.lat},{destination.lng}",
        "departureTime": departure.isoformat(timespec="seconds"),
        "vehicle[grossWeight]": round(weight_lb * KG_PER_LB),
        "alternatives": alternatives,
        "return": "polyline,summary",
        "spans": "duration,length,dynamicSpeedInfo,routeNumbers",
    }
    if via:
        params["via"] = f"{via[0]},{via[1]}!passThrough=true"
    data = _get(ROUTING_URL, params)
    return [parse_route(route) for route in data.get("routes", [])]

# Candidate via-points to force a genuinely different route.
def detour_waypoints(origin: Place, destination: Place) -> list[LatLng]:
    distance = haversine_mi(origin.latlng, destination.latlng)
    heading = bearing_deg(origin.latlng, destination.latlng)
    midpoint = destination_point(origin.latlng, heading, distance / 2)
    waypoints = []
    for share in (0.15, 0.30):
        offset = min(max(distance * share, 5), 300)
        for side in (90, -90):
            waypoints.append(destination_point(midpoint, (heading + side) % 360, offset))
    return waypoints

# True if two routes follow essentially the same roads.
def is_similar(a: ProviderRoute, b: ProviderRoute, tolerance_mi: float = 3.0) -> bool:
    cum_a, cum_b = cumulative_miles(a.points), cumulative_miles(b.points)
    samples = 20
    total = 0.0
    for i in range(1, samples):
        fraction = i / samples
        total += haversine_mi(
            point_at_mile(a.points, cum_a, cum_a[-1] * fraction),
            point_at_mile(b.points, cum_b, cum_b[-1] * fraction),
        )
    return total / (samples - 1) < tolerance_mi

# Return up to three distinct truck routes.
def fetch_routes(
    origin: Place, destination: Place, departure: datetime, weight_lb: float
) -> list[ProviderRoute]:
    hour = departure.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
    cache_key = (
        f"routes:{origin.lat:.4f},{origin.lng:.4f}:{destination.lat:.4f},{destination.lng:.4f}"
        f":{int(hour.timestamp())}:{round(weight_lb)}"
    )
    routes = cache.get(cache_key)
    if routes is None:
        routes = _fetch_distinct_routes(origin, destination, departure, weight_lb)
        cache.set(cache_key, routes, ROUTE_CACHE_SECONDS)
    return routes

# # Return up to three distinct truck routes.
def _fetch_distinct_routes(
    origin: Place, destination: Place, departure: datetime, weight_lb: float
) -> list[ProviderRoute]:
    routes = _request_routes(
        origin, destination, departure, weight_lb, alternatives=ROUTE_COUNT - 1
    )
    if not routes:
        raise HereError("No truck route found between these locations.")

    for via in detour_waypoints(origin, destination):
        if len(routes) >= ROUTE_COUNT:
            break
        try:
            candidates = _request_routes(origin, destination, departure, weight_lb, via=via)
        except HereError:
            continue  # a detour point may be unroutable (e.g. in a lake); try the next
        for candidate in candidates:
            if not any(is_similar(candidate, existing) for existing in routes):
                routes.append(replace(candidate, generated=True))
                break

    return routes[:ROUTE_COUNT]