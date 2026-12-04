from datetime import UTC, datetime, timedelta, timezone

import pytest
from django.core.cache import cache

from routing.services import weather
from routing.services.weather import (
    Forecasts,
    HourlySeries,
    choose_grid,
    fetch_forecasts,
    snap,
    window_start,
)

START = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()


def series(wind=(10.0, 20.0, 30.0), rain=(0.0, 0.2, 0.6), snow=(0.0, 0.0, 1.5)) -> HourlySeries:
    return HourlySeries(START, tuple(wind), tuple(w + 5 for w in wind), tuple(rain), tuple(snow))


def test_wind_is_interpolated_between_hours():
    reading = series().at(START + timedelta(minutes=30))
    assert reading.wind_mph == pytest.approx(15.0)
    assert reading.gust_mph == pytest.approx(20.0)


def test_precipitation_uses_the_hour_covering_the_time():
    # 12:30 falls in the 12:00-13:00 bucket, reported at the 13:00 timestamp.
    reading = series().at(START + timedelta(minutes=30))
    assert reading.rain_in_hr == 0.2
    assert series().at(START + timedelta(hours=1, minutes=1)).snow_in_hr == 1.5


def test_times_outside_the_series_are_clamped():
    assert series().at(START - timedelta(hours=5)).wind_mph == 10.0
    assert series().at(START + timedelta(days=5)).wind_mph == 30.0


def test_reading_converts_to_risk_sample():
    sample = series().hour(2).as_sample()
    assert (sample.wind_mph, sample.rain_in_hr, sample.snow_in_hr) == (30.0, 0.6, 1.5)


def test_snap_rounds_to_grid():
    assert snap((39.7392, -104.9903)) == (39.7, -105.0)
    assert snap((39.76, -104.94)) == (39.8, -104.9)


def test_window_start_floors_to_utc_hour():
    local = datetime(2026, 12, 5, 8, 45, tzinfo=timezone(timedelta(hours=-7)))
    assert window_start(local) == datetime(2026, 12, 5, 15, 0, tzinfo=UTC)


def test_fetch_dedupes_batches_and_caches(monkeypatch):
    calls = []

    def fake_batch(locations, start):
        calls.append(list(locations))
        return [series() for _ in locations]

    monkeypatch.setattr(weather, "_fetch_batch", fake_batch)
    monkeypatch.setattr(weather, "BATCH_SIZE", 2)

    points = [(40.01, -100.0), (40.02, -100.01), (41.0, -100.0), (42.0, -100.0)]
    forecasts = fetch_forecasts(points, START)
    assert forecasts.grid == 0.1
    assert set(forecasts.by_location) == {(40.0, -100.0), (41.0, -100.0), (42.0, -100.0)}
    assert sorted(len(batch) for batch in calls) == [1, 2]  # 3 unique locations, batches of 2

    calls.clear()
    fetch_forecasts(points, START)
    assert calls == []  # everything served from cache


def test_parse_series_combines_rain_and_showers_and_handles_nulls():
    payload = {
        "hourly": {
            "time": [int(START.timestamp()), int(START.timestamp()) + 3600],
            "wind_speed_10m": [12.0, None],
            "wind_gusts_10m": [20.0, 22.0],
            "rain": [0.1, 0.0],
            "showers": [0.05, None],
            "snowfall": [0.0, 0.3],
        }
    }
    parsed = weather._parse_series(payload)
    assert parsed.start == START
    assert parsed.rain_in == pytest.approx((0.15, 0.0))
    assert parsed.wind_mph == (12.0, 0.0)


def test_snap_supports_coarser_grids():
    assert snap((39.7392, -104.9903), grid=0.25) == (39.75, -105.0)
    assert snap((39.7392, -104.9903), grid=1.0) == (40.0, -105.0)


def test_choose_grid_coarsens_to_stay_within_the_location_budget():
    line = [(40.0, -100.0 + i * 0.1) for i in range(40)]  # 40 points on the 0.1 grid
    assert choose_grid(line, max_locations=40) == 0.1
    assert choose_grid(line, max_locations=21) == 0.2  # 0.2 grid -> 21 locations
    assert choose_grid(line, max_locations=20) == 0.25
    assert choose_grid(line, max_locations=1) == 1.0  # coarsest grid is the floor


def test_forecasts_look_up_points_through_their_grid():
    forecasts = Forecasts(0.5, {(40.0, -100.0): series()})
    assert forecasts.for_point((40.2, -99.8)) is forecasts.by_location[(40.0, -100.0)]


def test_fetch_respects_the_location_budget(monkeypatch):
    monkeypatch.setattr(
        weather, "_fetch_batch", lambda locations, start: [series() for _ in locations]
    )
    points = [(40.0, -100.0 + i * 0.1) for i in range(40)]
    forecasts = fetch_forecasts(points, START, max_locations=10)
    assert len(forecasts.by_location) <= 10
    assert all(forecasts.for_point(p) for p in points)
