import pytest

from trips.risk import Risk, Weather, assess, rain_risk, snow_risk, wind_risk

LOW, MODERATE, HIGH, SEVERE, NO_TRAVEL = Risk


@pytest.mark.parametrize(
    ("mph", "expected"),
    [
        (0, LOW), (24.9, LOW), (25, MODERATE), (34.9, MODERATE), (35, HIGH), (44.9, HIGH),
        (45, SEVERE), (54.9, SEVERE), (55, NO_TRAVEL), (90, NO_TRAVEL),
    ],
)  # fmt: skip
def test_wind_with_a_light_load(mph, expected):
    assert wind_risk(mph, load_lb=10_000) is expected


@pytest.mark.parametrize(
    ("mph", "load", "expected"),
    [
        (45, 30_000, SEVERE), (45, 30_001, NO_TRAVEL), (54.9, 30_001, NO_TRAVEL),
        (44.9, 30_001, HIGH),
        (35, 40_000, HIGH), (35, 40_001, SEVERE), (44.9, 40_001, SEVERE),
        (34.9, 45_000, MODERATE), (55, 0, NO_TRAVEL),
    ],
)  # fmt: skip
def test_load_rules(mph, load, expected):
    assert wind_risk(mph, load) is expected


@pytest.mark.parametrize(
    ("rate", "expected"),
    [
        (0, LOW), (0.099, LOW), (0.10, MODERATE), (0.249, MODERATE), (0.25, HIGH), (0.499, HIGH),
        (0.50, SEVERE), (1.00, SEVERE), (1.001, NO_TRAVEL),
    ],
)  # fmt: skip
def test_rain(rate, expected):
    assert rain_risk(rate) is expected


@pytest.mark.parametrize(
    ("rate", "expected"),
    [
        (0.49, LOW), (0.5, MODERATE), (0.99, MODERATE), (1.0, HIGH), (1.99, HIGH),
        (2.0, SEVERE), (3.0, SEVERE), (3.01, NO_TRAVEL),
    ],
)  # fmt: skip
def test_snow(rate, expected):
    assert snow_risk(rate) is expected


def test_worst_condition_decides():
    result = assess(Weather(gust_mph=30, wind_mph=20, rain_in_hr=0.6, snow_in_hr=0), 10_000)
    assert (result.level, result.cause, result.raised_by_load) == (SEVERE, "rain", False)


def test_gusts_are_scored_and_the_load_is_named():
    result = assess(Weather(gust_mph=40, wind_mph=15, rain_in_hr=0, snow_in_hr=0), 42_000)
    assert (result.level, result.cause, result.raised_by_load) == (SEVERE, "wind", True)


@pytest.mark.parametrize(
    "weather",
    [None, Weather(None, 5, 0, 0), Weather(5, 5, None, 0), Weather(5, 5, 0, None)],
)
def test_missing_weather_is_never_low(weather):
    assert assess(weather, 10_000).level is None
