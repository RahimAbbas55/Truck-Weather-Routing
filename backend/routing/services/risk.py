"""
Weather risk classification for a single checkpoint.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum


class RiskLevel(IntEnum):
    """Ordered risk levels: a higher value is more dangerous."""

    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4

    @property
    def label(self) -> str:
        return self.name.replace("_", " ").title()


@dataclass(frozen=True)
class Threshold:
    """The value at which a weather condition reaches `level`."""

    minimum: float
    level: RiskLevel
    inclusive: bool = True

    def matches(self, value: float) -> bool:
        return value >= self.minimum if self.inclusive else value > self.minimum


# Ordered from most to least severe; the first match wins.
WIND_MPH_THRESHOLDS = (
    Threshold(55, RiskLevel.NO_TRAVEL),
    Threshold(45, RiskLevel.SEVERE),
    Threshold(35, RiskLevel.HIGH),
    Threshold(25, RiskLevel.MODERATE),
)

RAIN_IN_HR_THRESHOLDS = (
    Threshold(1.00, RiskLevel.NO_TRAVEL, inclusive=False),
    Threshold(0.50, RiskLevel.SEVERE),
    Threshold(0.25, RiskLevel.HIGH),
    Threshold(0.10, RiskLevel.MODERATE),
)

SNOW_IN_HR_THRESHOLDS = (
    Threshold(3.0, RiskLevel.NO_TRAVEL, inclusive=False),
    Threshold(2.0, RiskLevel.SEVERE),
    Threshold(1.0, RiskLevel.HIGH),
    Threshold(0.5, RiskLevel.MODERATE),
)

# Load rules: heavier trucks are more exposed to crosswinds.
SEVERE_WIND_NO_TRAVEL_ABOVE_LB = 30_000  # 45–54 mph + >30,000 lb -> No Travel
HIGH_WIND_SEVERE_ABOVE_LB = 40_000  # 35–44 mph + >40,000 lb -> Severe
# (>= 55 mph is already No Travel for any load via WIND_MPH_THRESHOLDS.)


def classify(value: float, thresholds: tuple[Threshold, ...]) -> RiskLevel:
    """Return the risk level for `value` against an ordered threshold table."""
    for threshold in thresholds:
        if threshold.matches(value):
            return threshold.level
    return RiskLevel.LOW


def apply_load_rules(wind_level: RiskLevel, weight_lb: float) -> RiskLevel:
    """Escalate a wind risk level according to the truck's load weight."""
    if wind_level == RiskLevel.SEVERE and weight_lb > SEVERE_WIND_NO_TRAVEL_ABOVE_LB:
        return RiskLevel.NO_TRAVEL
    if wind_level == RiskLevel.HIGH and weight_lb > HIGH_WIND_SEVERE_ABOVE_LB:
        return RiskLevel.SEVERE
    return wind_level


@dataclass(frozen=True)
class WeatherSample:
    """Forecast conditions at one place and time."""

    wind_mph: float
    rain_in_hr: float
    snow_in_hr: float


@dataclass(frozen=True)
class RiskAssessment:
    """Risk at a checkpoint, with the per-condition breakdown behind it."""

    level: RiskLevel
    wind: RiskLevel
    rain: RiskLevel
    snow: RiskLevel
    load_adjusted: bool  # True when the load rules raised the wind level

    @property
    def drivers(self) -> tuple[str, ...]:
        """The condition(s) responsible for the overall level; empty when Low."""
        if self.level == RiskLevel.LOW:
            return ()
        conditions = (("wind", self.wind), ("rain", self.rain), ("snow", self.snow))
        return tuple(name for name, level in conditions if level == self.level)


def assess(sample: WeatherSample, weight_lb: float) -> RiskAssessment:
    """Classify a checkpoint: the overall level is the worst single condition."""
    base_wind = classify(sample.wind_mph, WIND_MPH_THRESHOLDS)
    wind = apply_load_rules(base_wind, weight_lb)
    rain = classify(sample.rain_in_hr, RAIN_IN_HR_THRESHOLDS)
    snow = classify(sample.snow_in_hr, SNOW_IN_HR_THRESHOLDS)
    return RiskAssessment(
        level=max(wind, rain, snow),
        wind=wind,
        rain=rain,
        snow=snow,
        load_adjusted=wind != base_wind,
    )
