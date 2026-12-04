"""
Open-Meteo forecast client (https://open-meteo.com/en/docs). No API key required.
Design:
- Locations are snapped to a grid (0.1 degree, ~7 mi, by default), close to the forecast
  models' own resolution, so nearby checkpoints on different routes share one forecast.
- Open-Meteo's free tier counts every location as one API call (600 per minute, 10,000 per
  day). Each lookup is capped at MAX_LOCATIONS by coarsening the grid for very long trips,
  so a plan plus its heatmap always fits inside the per-minute limit.
- Up to 100 locations go in a single request, and batches run in parallel.
- Every snapped location's hourly series is cached, so re-planning the same trip
  (or loading the heatmap right after the plan) is mostly cache hits.
"""

from __future__ import annotations

import logging
import math
import time
from collections.abc import Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import requests
from django.core.cache import cache

from .geo import LatLng
from .risk import WeatherSample

logger = logging.getLogger(__name__)

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
HOURLY_VARIABLES = "wind_speed_10m,wind_gusts_10m,rain,showers,snowfall"
WINDOW_HOURS = 96  # forecast hours fetched from the departure hour onwards
GRID_OPTIONS_DEGREES = (0.1, 0.2, 0.25, 0.5, 1.0)  # finest first
MAX_LOCATIONS = 300  # per lookup; a plan + heatmap stays under 600/minute
# Smaller batches in parallel: a 300-location lookup is 6 requests at once, and if one
# stalls, retrying it re-fetches only 50 locations.
BATCH_SIZE = 50
MAX_PARALLEL_REQUESTS = 6
# Open-Meteo normally answers in 0.4-1.6 s but occasionally stalls; give up on a request
# after 10 s and try it once more rather than failing the whole plan.
REQUEST_TIMEOUT = (5, 10)  # (connect, read) seconds
ATTEMPTS = 2
RETRY_DELAY_SECONDS = 0.5

_session = requests.Session()


class WeatherError(Exception):
    """The forecast could not be retrieved."""


@dataclass(frozen=True)
class WeatherReading:
    wind_mph: float
    gust_mph: float
    rain_in_hr: float
    snow_in_hr: float

    def as_sample(self) -> WeatherSample:
        return WeatherSample(self.wind_mph, self.rain_in_hr, self.snow_in_hr)


# Hourly forecast for one location, starting at `start` (UTC, on the hour).
@dataclass(frozen=True)
class HourlySeries:
    start: datetime
    wind_mph: tuple[float, ...]
    gust_mph: tuple[float, ...]
    rain_in: tuple[float, ...]  # rain + showers, total over the preceding hour
    snow_in: tuple[float, ...]  # snowfall, total over the preceding hour

    @property
    def hours(self) -> int:
        return len(self.wind_mph)

    def at(self, when: datetime) -> WeatherReading:
        """
        Forecast at an exact time.
        Wind is instantaneous, so it is interpolated between the surrounding hours.
        Rain and snow are totals for the hour *ending* at each timestamp, so we use
        the bucket that covers `when` (the next whole hour) as the in/hr rate.
        """
        last = self.hours - 1
        offset = (when - self.start).total_seconds() / 3600
        offset = min(max(offset, 0.0), float(last))
        lower = math.floor(offset)
        upper = min(lower + 1, last)
        fraction = offset - lower
        bucket = min(math.ceil(offset), last)

        def lerp(values: tuple[float, ...]) -> float:
            return values[lower] + (values[upper] - values[lower]) * fraction

        return WeatherReading(
            wind_mph=lerp(self.wind_mph),
            gust_mph=lerp(self.gust_mph),
            rain_in_hr=self.rain_in[bucket],
            snow_in_hr=self.snow_in[bucket],
        )

    # Forecast at whole hour `index` of the series (used by the heatmap).
    def hour(self, index: int) -> WeatherReading:
        return self.at(self.start + timedelta(hours=index))


# Round a location to a forecast grid; forecasts are keyed by this.
def snap(point: LatLng, grid: float = GRID_OPTIONS_DEGREES[0]) -> LatLng:
    return (
        round(round(point[0] / grid) * grid, 4),
        round(round(point[1] / grid) * grid, 4),
    )


# The finest grid on which `points` need at most `max_locations` forecasts.
def choose_grid(points: Sequence[LatLng], max_locations: int = MAX_LOCATIONS) -> float:
    for grid in GRID_OPTIONS_DEGREES:
        if len({snap(point, grid) for point in points}) <= max_locations:
            return grid
    return GRID_OPTIONS_DEGREES[-1]


# Hourly forecasts for a set of points, looked up through the grid they were fetched on.
@dataclass(frozen=True)
class Forecasts:
    grid: float
    by_location: dict[LatLng, HourlySeries]

    def for_point(self, point: LatLng) -> HourlySeries:
        return self.by_location[snap(point, self.grid)]


# The departure time floored to the hour, in UTC.
def window_start(departure: datetime) -> datetime:
    return departure.astimezone(UTC).replace(minute=0, second=0, microsecond=0)


def _cache_key(location: LatLng, start: datetime) -> str:
    return f"wx:{location[0]}:{location[1]}:{int(start.timestamp())}"


def _values(hourly: dict, name: str) -> tuple[float, ...]:
    return tuple(float(v) if v is not None else 0.0 for v in hourly[name])


def _parse_series(payload: dict) -> HourlySeries:
    hourly = payload["hourly"]
    rain = _values(hourly, "rain")
    showers = _values(hourly, "showers")
    return HourlySeries(
        start=datetime.fromtimestamp(hourly["time"][0], tz=UTC),
        wind_mph=_values(hourly, "wind_speed_10m"),
        gust_mph=_values(hourly, "wind_gusts_10m"),
        rain_in=tuple(r + s for r, s in zip(rain, showers)),
        snow_in=_values(hourly, "snowfall"),
    )


# GET Open-Meteo, retrying once after a timeout, dropped connection or server error.
# Rate limits (429) and bad requests (4xx) are not retried: repeating them can't help.
def _get_with_retry(params: dict) -> requests.Response:
    for attempt in range(1, ATTEMPTS + 1):
        try:
            response = _session.get(OPEN_METEO_URL, params=params, timeout=REQUEST_TIMEOUT)
        except requests.RequestException as exc:
            logger.warning("Open-Meteo request failed (attempt %d): %s", attempt, exc)
            if attempt == ATTEMPTS:
                raise WeatherError(
                    "Could not reach the weather service. Please try again."
                ) from exc
        else:
            if response.status_code < 500 or attempt == ATTEMPTS:
                return response
            logger.warning("Open-Meteo returned %s (attempt %d)", response.status_code, attempt)
        time.sleep(RETRY_DELAY_SECONDS)
    raise AssertionError("unreachable")  # the loop always returns or raises


def _fetch_batch(locations: Sequence[LatLng], start: datetime) -> list[HourlySeries]:
    end = start + timedelta(hours=WINDOW_HOURS)
    params = {
        "latitude": ",".join(str(lat) for lat, _ in locations),
        "longitude": ",".join(str(lng) for _, lng in locations),
        "hourly": HOURLY_VARIABLES,
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timezone": "GMT",
        "timeformat": "unixtime",
        "start_hour": start.strftime("%Y-%m-%dT%H:%M"),
        "end_hour": end.strftime("%Y-%m-%dT%H:%M"),
    }
    response = _get_with_retry(params)
    if response.status_code == 429:
        raise WeatherError("Weather service rate limit reached. Please wait a moment and retry.")
    if not response.ok:
        reason = (
            response.json().get("reason", "")
            if "json" in response.headers.get("content-type", "")
            else ""
        )
        logger.warning(
            "Open-Meteo returned %s: %s", response.status_code, reason or response.text[:300]
        )
        raise WeatherError(f"The weather service rejected the request. {reason}".strip())

    data = response.json()
    payloads = data if isinstance(data, list) else [data]  # one location -> a bare object
    return [_parse_series(payload) for payload in payloads]


# Hourly forecasts from `start` for every point. Cached locations come from the cache;
# the rest are fetched in parallel batches.
def fetch_forecasts(
    points: Iterable[LatLng], start: datetime, max_locations: int = MAX_LOCATIONS
) -> Forecasts:
    points = list(points)
    grid = choose_grid(points, max_locations)
    locations = list(dict.fromkeys(snap(point, grid) for point in points))
    forecasts: dict[LatLng, HourlySeries] = {}
    missing = []
    for location in locations:
        cached = cache.get(_cache_key(location, start))
        if cached is not None:
            forecasts[location] = cached
        else:
            missing.append(location)

    batches = [missing[i : i + BATCH_SIZE] for i in range(0, len(missing), BATCH_SIZE)]
    if batches:
        with ThreadPoolExecutor(max_workers=min(MAX_PARALLEL_REQUESTS, len(batches))) as pool:
            results = pool.map(lambda batch: _fetch_batch(batch, start), batches)
            for batch, series_list in zip(batches, results):
                for location, series in zip(batch, series_list):
                    forecasts[location] = series
                    cache.set(_cache_key(location, start), series)

    logger.info(
        "Forecasts: %d locations on a %.2f deg grid, %d fetched in %d request(s)",
        len(locations),
        grid,
        len(missing),
        len(batches),
    )
    return Forecasts(grid, forecasts)
