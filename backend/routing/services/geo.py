"""
Geodesic helpers for route geometry.
Coordinates are (lat, lng) tuples internally. Distances are in miles.
"""

from __future__ import annotations

import math
from bisect import bisect_right
from collections.abc import Sequence

LatLng = tuple[float, float]
EARTH_RADIUS_MI = 3958.7613
METERS_PER_MILE = 1609.344


# Great-circle distance between two points in miles.
def haversine_mi(a: LatLng, b: LatLng) -> float:
    lat1, lng1, lat2, lng2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_MI * math.asin(math.sqrt(h))


# Distance from the start of the line to each point, in miles.
def cumulative_miles(points: Sequence[LatLng]) -> list[float]:
    totals = [0.0]
    for previous, current in zip(points, points[1:]):
        totals.append(totals[-1] + haversine_mi(previous, current))
    return totals


def interpolate(a: LatLng, b: LatLng, fraction: float) -> LatLng:
    return (a[0] + (b[0] - a[0]) * fraction, a[1] + (b[1] - a[1]) * fraction)


# The point `mile` miles along the line (clamped to its ends).
def point_at_mile(points: Sequence[LatLng], cumulative: Sequence[float], mile: float) -> LatLng:
    if mile <= 0:
        return points[0]
    if mile >= cumulative[-1]:
        return points[-1]
    index = bisect_right(cumulative, mile) - 1
    segment = cumulative[index + 1] - cumulative[index]
    fraction = (mile - cumulative[index]) / segment if segment else 0.0
    return interpolate(points[index], points[index + 1], fraction)


# Initial compass bearing from a to b (0 = north, 90 = east).
def bearing_deg(a: LatLng, b: LatLng) -> float:
    lat1, lat2 = math.radians(a[0]), math.radians(b[0])
    d_lng = math.radians(b[1] - a[1])
    x = math.sin(d_lng) * math.cos(lat2)
    y = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(d_lng)
    return (math.degrees(math.atan2(x, y)) + 360) % 360


# The point reached by travelling `distance_mi` from `start` on `bearing`.
def destination_point(start: LatLng, bearing: float, distance_mi: float) -> LatLng:
    angular = distance_mi / EARTH_RADIUS_MI
    theta = math.radians(bearing)
    lat1, lng1 = math.radians(start[0]), math.radians(start[1])
    lat2 = math.asin(
        math.sin(lat1) * math.cos(angular) + math.cos(lat1) * math.sin(angular) * math.cos(theta)
    )
    lng2 = lng1 + math.atan2(
        math.sin(theta) * math.sin(angular) * math.cos(lat1),
        math.cos(angular) - math.sin(lat1) * math.sin(lat2),
    )
    return (math.degrees(lat2), (math.degrees(lng2) + 540) % 360 - 180)


# Distance from point to the start-end segment, in degrees (fine for simplification).
def _perpendicular_distance(point: LatLng, start: LatLng, end: LatLng) -> float:
    (py, px), (ay, ax), (by, bx) = point, start, end
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def simplify(points: Sequence[LatLng], tolerance_deg: float = 0.002) -> list[LatLng]:
    """
    Ramer-Douglas-Peucker simplification (iterative, so long routes can't overflow the stack).
    0.002 degrees is roughly 200 m: invisible at route zoom levels, but it cuts a
    cross-country route from tens of thousands of points to a few hundred.
    """
    if len(points) < 3:
        return list(points)
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        max_distance, index = 0.0, first
        for i in range(first + 1, last):
            distance = _perpendicular_distance(points[i], points[first], points[last])
            if distance > max_distance:
                max_distance, index = distance, i
        if max_distance > tolerance_deg:
            keep[index] = True
            stack.extend(((first, index), (index, last)))
    return [point for point, kept in zip(points, keep) if kept]
