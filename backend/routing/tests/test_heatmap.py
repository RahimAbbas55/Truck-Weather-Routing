from datetime import UTC, datetime

import pytest

from routing.services import heatmap, weather
from routing.services.geo import haversine_mi
from routing.services.heatmap import (
    CORRIDOR_MI,
    HOURS,
    build_heatmap,
    choose_cells,
    corridor_cells,
)
from routing.services.risk import RiskLevel
from routing.services.weather import Forecasts, HourlySeries

DEPARTURE = datetime(2026, 12, 5, 14, 30, tzinfo=UTC)
EAST_WEST = [(40.0, -100.0), (40.0, -97.0)]  # ~160 miles along 40N
CELL = 0.4


def test_corridor_cells_lie_near_the_route():
    cells = corridor_cells([EAST_WEST], CELL)
    assert cells
    route_points = [(40.0, lng / 10) for lng in range(-1000, -969)]
    nearest = [min(haversine_mi(cell, p) for p in route_points) for cell in cells]
    assert max(nearest) <= CORRIDOR_MI + 5  # +5: route sampled every 10 mi
    assert all(39.0 <= lat <= 41.0 for lat, _ in cells)


def test_corridor_covers_the_route_itself():
    cells = corridor_cells([EAST_WEST], CELL)
    for lng in (-100.0, -98.5, -97.0):
        assert min(haversine_mi(cell, (40.0, lng)) for cell in cells) < 20


def test_overlapping_routes_share_cells():
    one = corridor_cells([EAST_WEST], CELL)
    both = corridor_cells([EAST_WEST, [(40.05, -100.0), (40.05, -97.0)]], CELL)
    assert len(both) == len(set(both))
    assert len(both) < 2 * len(one)


def test_cells_are_on_the_forecast_grid():
    for cell in corridor_cells([EAST_WEST], CELL):
        assert weather.snap(cell) == cell


def test_choose_cells_coarsens_long_corridors(monkeypatch):
    short_size, short_cells = choose_cells([EAST_WEST])
    assert short_size == 0.4
    monkeypatch.setattr(heatmap, "MAX_CELLS", len(short_cells) - 1)
    coarser_size, coarser_cells = choose_cells([EAST_WEST])
    assert coarser_size > 0.4
    assert len(coarser_cells) < len(short_cells)


@pytest.fixture
def fake_forecasts(monkeypatch):
    """Wind rises 1 mph per hour from 20 mph; snow appears at hour 10."""
    hours = weather.WINDOW_HOURS + 1
    wind = tuple(20.0 + h for h in range(hours))
    snow = tuple(2.5 if h == 10 else 0.0 for h in range(hours))
    series = HourlySeries(weather.window_start(DEPARTURE), wind, wind, (0.0,) * hours, snow)

    def fake(points, start, max_locations=weather.MAX_LOCATIONS):
        return Forecasts(0.1, {weather.snap(p): series for p in points})

    monkeypatch.setattr(weather, "fetch_forecasts", fake)


def test_heatmap_has_one_row_per_hour_and_one_value_per_cell(fake_forecasts):
    result = build_heatmap([EAST_WEST], DEPARTURE, weight_lb=20_000)
    assert result.start == datetime(2026, 12, 5, 14, 0, tzinfo=UTC)
    assert result.cell_degrees == 0.4
    for grid in (result.risk, result.wind_mph, result.rain_in_hr, result.snow_in_hr):
        assert len(grid) == HOURS
        assert all(len(row) == len(result.cells) for row in grid)


def test_heatmap_risk_follows_the_hourly_forecast(fake_forecasts):
    result = build_heatmap([EAST_WEST], DEPARTURE, weight_lb=20_000)
    assert result.risk[0][0] == RiskLevel.LOW  # 20 mph
    assert result.risk[10][0] == RiskLevel.SEVERE  # 2.5 in/hr snow
    assert result.risk[15][0] == RiskLevel.HIGH  # 35 mph
    assert result.wind_mph[15][0] == 35.0


def test_heatmap_applies_load_rules(fake_forecasts):
    light = build_heatmap([EAST_WEST], DEPARTURE, weight_lb=20_000)
    heavy = build_heatmap([EAST_WEST], DEPARTURE, weight_lb=45_000)
    assert light.risk[15][0] == RiskLevel.HIGH
    assert heavy.risk[15][0] == RiskLevel.SEVERE  # 35-44 mph + > 40,000 lb
    assert heavy.risk[25][0] == RiskLevel.NO_TRAVEL  # 45 mph + > 30,000 lb


def test_resample_includes_both_ends():
    points = heatmap._resample(EAST_WEST, 10)
    assert points[0] == EAST_WEST[0] and points[-1] == EAST_WEST[-1]
