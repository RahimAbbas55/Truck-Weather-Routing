"""
Checkpoint sampling: points every N road miles, each with the truck's ETA.
"""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from .geo import LatLng, cumulative_miles, point_at_mile
from .here import ProviderRoute


@dataclass(frozen=True)
class CheckpointSample:
    index: int
    mile: float  # road miles from the origin
    position: LatLng
    eta: datetime
    segment_miles: float  # length of road this checkpoint represents (for risk mileage)


# Seconds since departure at `mile`, interpolated between time marks.
def interpolate_seconds(
    mark_miles: Sequence[float], mark_seconds: Sequence[float], mile: float
) -> float:
    if mile <= mark_miles[0]:
        return mark_seconds[0]
    if mile >= mark_miles[-1]:
        return mark_seconds[-1]
    index = bisect_right(mark_miles, mile) - 1
    span = mark_miles[index + 1] - mark_miles[index]
    if span <= 0:
        return mark_seconds[index + 1]
    fraction = (mile - mark_miles[index]) / span
    return mark_seconds[index] + (mark_seconds[index + 1] - mark_seconds[index]) * fraction


# Place checkpoints at the origin, every `interval_mi` road miles, and the destination.
def sample_checkpoints(
    route: ProviderRoute, departure: datetime, interval_mi: float
) -> list[CheckpointSample]:
    if interval_mi <= 0:
        raise ValueError("interval_mi must be positive")

    geometric = cumulative_miles(route.points)
    geometric_total = geometric[-1]
    road_total = route.distance_mi or geometric_total
    # Straight lines between polyline points slightly under-measure the road;
    # scale so checkpoint miles match the provider's reported distance.
    scale = road_total / geometric_total if geometric_total else 1.0

    mark_miles = [geometric[index] for index, _ in route.time_marks]
    mark_seconds = [seconds for _, seconds in route.time_marks]

    road_miles = []
    mile = 0.0
    while mile < road_total:
        road_miles.append(mile)
        mile += interval_mi
    road_miles.append(road_total)

    samples = []
    for index, road_mile in enumerate(road_miles):
        geometric_mile = road_mile / scale
        previous_edge = 0.0 if index == 0 else (road_miles[index - 1] + road_mile) / 2
        next_edge = (
            road_total if index == len(road_miles) - 1 else (road_mile + road_miles[index + 1]) / 2
        )
        seconds = interpolate_seconds(mark_miles, mark_seconds, geometric_mile)
        samples.append(
            CheckpointSample(
                index=index,
                mile=road_mile,
                position=point_at_mile(route.points, geometric, geometric_mile),
                eta=departure + timedelta(seconds=seconds),
                segment_miles=next_edge - previous_edge,
            )
        )
    return samples
