import pytest
from routing.services.here import ProviderRoute
from routing.services.geo import cumulative_miles
from datetime import datetime, timedelta, timezone
from routing.services.checkpoints import interpolate_seconds, sample_checkpoints
DEPARTURE = datetime(2026, 12, 5, 14, 0, tzinfo=timezone.utc)

# A straight route along 40N with 101 evenly spaced points.
def east_west_route(time_marks=None, distance_scale=1.0) -> ProviderRoute:
    points = [(40.0, -100.0 + i * 0.02) for i in range(101)]
    geometric = cumulative_miles(points)[-1]
    marks = time_marks or [(0, 0.0), (100, 36000.0)]
    return ProviderRoute(points, marks, geometric * distance_scale, marks[-1][1])

def test_interpolate_seconds_between_marks_and_clamps():
    miles, seconds = [0.0, 10.0, 30.0], [0.0, 600.0, 1800.0]
    assert interpolate_seconds(miles, seconds, 5) == 300
    assert interpolate_seconds(miles, seconds, 20) == 1200
    assert interpolate_seconds(miles, seconds, -1) == 0
    assert interpolate_seconds(miles, seconds, 99) == 1800

@pytest.mark.parametrize("interval", [10, 25, 50])
def test_checkpoints_are_spaced_by_interval_and_end_at_destination(interval):
    route = east_west_route()
    checkpoints = sample_checkpoints(route, DEPARTURE, interval)
    miles = [c.mile for c in checkpoints]
    assert miles[0] == 0
    assert miles[-1] == pytest.approx(route.distance_mi)
    assert all(b - a == pytest.approx(interval) for a, b in zip(miles[:-2], miles[1:-1]))
    assert checkpoints[0].position == route.points[0]
    assert checkpoints[-1].position == route.points[-1]

def test_segment_miles_cover_the_whole_route():
    route = east_west_route()
    checkpoints = sample_checkpoints(route, DEPARTURE, 25)
    assert sum(c.segment_miles for c in checkpoints) == pytest.approx(route.distance_mi)

# First half of the points takes 3 hours, the second half 1 hour.
def test_eta_follows_uneven_speeds():
    route = east_west_route(time_marks=[(0, 0.0), (50, 10800.0), (100, 14400.0)])
    checkpoints = sample_checkpoints(route, DEPARTURE, 10)
    halfway = min(checkpoints, key=lambda c: abs(c.mile - route.distance_mi / 2))
    assert halfway.eta - DEPARTURE == pytest.approx(timedelta(hours=3), abs=timedelta(minutes=10))
    assert checkpoints[-1].eta == DEPARTURE + timedelta(hours=4)

def test_miles_are_scaled_to_provider_distance():
    route = east_west_route(distance_scale=1.05)  # road is 5% longer than straight segments
    checkpoints = sample_checkpoints(route, DEPARTURE, 25)
    assert checkpoints[-1].mile == pytest.approx(route.distance_mi)
    assert checkpoints[-1].position == route.points[-1]

def test_rejects_non_positive_interval():
    with pytest.raises(ValueError):
        sample_checkpoints(east_west_route(), DEPARTURE, 0)