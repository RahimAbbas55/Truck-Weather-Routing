import pytest

from routing.services.geo import (
    bearing_deg,
    cumulative_miles,
    destination_point,
    haversine_mi,
    point_at_mile,
    simplify,
)

DENVER = (39.7392, -104.9903)
CHICAGO = (41.8781, -87.6298)


# Great-circle Denver -> Chicago is about 920 miles.
def test_haversine_matches_known_distance():
    assert haversine_mi(DENVER, CHICAGO) == pytest.approx(920, abs=5)


def test_haversine_zero_for_same_point():
    assert haversine_mi(DENVER, DENVER) == 0


def test_cumulative_miles_is_monotonic_and_totals_correctly():
    line = [(40.0, -100.0), (40.0, -99.0), (40.0, -98.0)]
    totals = cumulative_miles(line)
    assert totals[0] == 0
    assert totals == sorted(totals)
    assert totals[-1] == pytest.approx(haversine_mi(line[0], line[1]) * 2, rel=1e-6)


def test_point_at_mile_interpolates_and_clamps():
    line = [(40.0, -100.0), (40.0, -98.0)]
    totals = cumulative_miles(line)
    middle = point_at_mile(line, totals, totals[-1] / 2)
    assert middle[1] == pytest.approx(-99.0, abs=1e-6)
    assert point_at_mile(line, totals, -5) == line[0]
    assert point_at_mile(line, totals, totals[-1] + 5) == line[-1]


def test_bearing_cardinal_directions():
    assert bearing_deg((40, -100), (41, -100)) == pytest.approx(0, abs=0.01)
    assert bearing_deg((40, -100), (40, -99)) == pytest.approx(90, abs=1)


def test_destination_point_round_trip():
    target = destination_point(DENVER, bearing=90, distance_mi=100)
    assert haversine_mi(DENVER, target) == pytest.approx(100, rel=1e-3)


def test_simplify_drops_collinear_points_and_keeps_corners():
    straight = [(40.0, -100.0 + i * 0.01) for i in range(101)]
    assert simplify(straight) == [straight[0], straight[-1]]
    corner = [(40.0, -100.0), (40.0, -99.0), (41.0, -99.0)]
    assert simplify(corner) == corner
