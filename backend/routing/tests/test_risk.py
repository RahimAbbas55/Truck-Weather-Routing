import pytest

from routing.services.risk import (
    RAIN_IN_HR_THRESHOLDS,
    SNOW_IN_HR_THRESHOLDS,
    WIND_MPH_THRESHOLDS,
    WeatherSample,
    assess,
    classify,
)
from routing.services.risk import (
    RiskLevel as R,
)


@pytest.mark.parametrize(
    "mph, expected",
    [
        (0, R.LOW),
        (24.9, R.LOW),
        (25, R.MODERATE),
        (34.9, R.MODERATE),
        (35, R.HIGH),
        (44.9, R.HIGH),
        (45, R.SEVERE),
        (54.9, R.SEVERE),
        (55, R.NO_TRAVEL),
        (80, R.NO_TRAVEL),
    ],
)
def test_wind_bands(mph, expected):
    assert classify(mph, WIND_MPH_THRESHOLDS) == expected


@pytest.mark.parametrize(
    "inches, expected",
    [
        (0, R.LOW),
        (0.09, R.LOW),
        (0.10, R.MODERATE),
        (0.24, R.MODERATE),
        (0.25, R.HIGH),
        (0.49, R.HIGH),
        (0.50, R.SEVERE),
        (1.00, R.SEVERE),
        (1.01, R.NO_TRAVEL),
    ],
)
def test_rain_bands(inches, expected):
    assert classify(inches, RAIN_IN_HR_THRESHOLDS) == expected


@pytest.mark.parametrize(
    "inches, expected",
    [
        (0, R.LOW),
        (0.49, R.LOW),
        (0.5, R.MODERATE),
        (0.99, R.MODERATE),
        (1.0, R.HIGH),
        (1.99, R.HIGH),
        (2.0, R.SEVERE),
        (3.0, R.SEVERE),
        (3.01, R.NO_TRAVEL),
    ],
)
def test_snow_bands(inches, expected):
    assert classify(inches, SNOW_IN_HR_THRESHOLDS) == expected


@pytest.mark.parametrize(
    "mph, weight_lb, expected",
    [
        (55, 5_000, R.NO_TRAVEL),  # >= 55 mph: No Travel for any load
        (45, 30_000, R.SEVERE),  # exactly 30,000 lb is not "> 30,000"
        (45, 30_001, R.NO_TRAVEL),  # 45-54 mph + > 30,000 lb
        (54, 80_000, R.NO_TRAVEL),
        (35, 40_000, R.SEVERE - 1),  # exactly 40,000 lb stays High
        (35, 40_001, R.SEVERE),  # 35-44 mph + > 40,000 lb
        (44, 80_000, R.SEVERE),
        (30, 80_000, R.MODERATE),  # load rules don't touch Moderate wind
    ],
)
def test_load_rules(mph, weight_lb, expected):
    assert assess(WeatherSample(mph, 0, 0), weight_lb).level == expected


def test_overall_level_is_worst_condition():
    result = assess(WeatherSample(wind_mph=10, rain_in_hr=0.3, snow_in_hr=1.5), weight_lb=10_000)
    assert result.level == R.HIGH
    assert result.drivers == ("rain", "snow")


def test_load_adjusted_flag():
    assert assess(WeatherSample(40, 0, 0), 45_000).load_adjusted is True
    assert assess(WeatherSample(40, 0, 0), 20_000).load_adjusted is False


def test_low_risk_has_no_drivers():
    assert assess(WeatherSample(5, 0, 0), 10_000).drivers == ()


def test_level_labels():
    assert R.NO_TRAVEL.label == "No Travel"
    assert R.MODERATE.label == "Moderate"
