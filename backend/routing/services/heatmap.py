"""
Corridor weather heatmap: risk on a grid around the routes for every hour 0-48.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from . import weather
from .geo import LatLng, cumulative_miles, haversine_mi, point_at_mile
from .risk import assess

# Cell sizes to try, finest first. All are multiples of the 0.1 degree forecast grid.
CELL_OPTIONS_DEGREES = (0.4, 0.5, 0.6, 0.8, 1.0)
MAX_CELLS = 250  # keeps one heatmap well inside Open-Meteo's per-minute limit
CORRIDOR_MI = 40  # cells whose centre is within this distance of any route
SAMPLE_SPACING_MI = 10  # route resolution used to find corridor cells
HOURS = 49  # slider positions 0..48
MILES_PER_DEGREE_LAT = 69.0


@dataclass(frozen=True)
class Heatmap:
    start: datetime  # hour 0 (departure hour, UTC)
    cell_degrees: float
    cells: list[LatLng]  # cell centres
    # All indexed [hour][cell].
    risk: list[list[int]]
    wind_mph: list[list[float]]
    rain_in_hr: list[list[float]]
    snow_in_hr: list[list[float]]


# Points every `spacing_mi` along a line, including both ends.
def _resample(line: Sequence[LatLng], spacing_mi: float) -> list[LatLng]:
    if len(line) < 2:
        return list(line)
    totals = cumulative_miles(line)
    count = max(1, math.ceil(totals[-1] / spacing_mi))
    return [point_at_mile(line, totals, totals[-1] * i / count) for i in range(count + 1)]


# Centres of `cell_degrees` grid cells within CORRIDOR_MI of any route, in a stable order.
def corridor_cells(routes: Sequence[Sequence[LatLng]], cell_degrees: float) -> list[LatLng]:
    lat_reach = math.ceil(CORRIDOR_MI / (MILES_PER_DEGREE_LAT * cell_degrees)) + 1
    selected: set[tuple[int, int]] = set()

    for route in routes:
        for point in _resample(route, SAMPLE_SPACING_MI):
            miles_per_degree_lng = MILES_PER_DEGREE_LAT * math.cos(math.radians(point[0]))
            lng_reach = math.ceil(CORRIDOR_MI / (miles_per_degree_lng * cell_degrees)) + 1
            row, col = round(point[0] / cell_degrees), round(point[1] / cell_degrees)
            for i in range(row - lat_reach, row + lat_reach + 1):
                for j in range(col - lng_reach, col + lng_reach + 1):
                    if (i, j) in selected:
                        continue
                    centre = (i * cell_degrees, j * cell_degrees)
                    if haversine_mi(centre, point) <= CORRIDOR_MI:
                        selected.add((i, j))

    return [(round(i * cell_degrees, 4), round(j * cell_degrees, 4)) for i, j in sorted(selected)]


# The finest cell size whose corridor fits in MAX_CELLS, with its cells.
def choose_cells(routes: Sequence[Sequence[LatLng]]) -> tuple[float, list[LatLng]]:
    for cell_degrees in CELL_OPTIONS_DEGREES:
        cells = corridor_cells(routes, cell_degrees)
        if len(cells) <= MAX_CELLS:
            return cell_degrees, cells
    return cell_degrees, cells


def build_heatmap(
    routes: Sequence[Sequence[LatLng]], departure: datetime, weight_lb: float
) -> Heatmap:
    start = weather.window_start(departure)
    cell_degrees, cells = choose_cells(routes)
    forecasts = weather.fetch_forecasts(cells, start, max_locations=len(cells))
    series = [forecasts.for_point(cell) for cell in cells]

    risk, wind, rain, snow = [], [], [], []
    for hour in range(HOURS):
        readings = [s.hour(hour) for s in series]
        risk.append([int(assess(r.as_sample(), weight_lb).level) for r in readings])
        wind.append([round(r.wind_mph, 1) for r in readings])
        rain.append([round(r.rain_in_hr, 3) for r in readings])
        snow.append([round(r.snow_in_hr, 3) for r in readings])

    return Heatmap(start, cell_degrees, cells, risk, wind, rain, snow)
