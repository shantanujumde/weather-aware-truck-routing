import pytest

from trips.recommendation import RouteScore, recommend
from trips.risk import Risk

HOUR = 3600


def score(
    route_id, hours=10.0, low=100.0, moderate=0.0, high=0.0, severe=0.0, none=0.0, unknown=0.0
):
    miles = dict(zip(Risk, (low, moderate, high, severe, none), strict=True))
    return RouteScore(route_id, miles, unknown, hours * HOUR)


def test_average_risk_is_weighted_by_miles():
    assert score("A", low=50, high=50).average_risk == pytest.approx(1.0)


@pytest.mark.parametrize(
    ("a", "b", "words"),
    [
        # Each case lets A win on one preference while losing on every later one.
        (score("A", 20, high=90, low=0, severe=1), score("B", 10, severe=5), "Fewest Severe miles"),
        (score("A", 20, low=0, moderate=99, high=1), score("B", 10, high=5), "Fewest High miles"),
        (score("A", 20), score("B", 10, moderate=50), "Lowest average risk"),
        (score("A", 10), score("B", 12), "faster"),
    ],
)  # fmt: skip
def test_preferences_apply_in_order(a, b, words):
    result = recommend([b, a])
    assert (result.status, result.route_id) == ("recommended", "A")
    assert words in result.reason


def test_tiny_differences_do_not_hide_travel_time():
    result = recommend([score("A", 14, severe=0.2), score("B", 10, severe=0.4)])
    assert result.route_id == "B"


def test_half_miles_round_up_like_the_screen():
    result = recommend([score("A", severe=87.5), score("B", severe=262.5)])
    assert "88, against 263" in result.reason


def test_no_travel_route_is_never_recommended():
    result = recommend([score("A", 5, none=0.3), score("B", 15, severe=80)])
    assert (result.status, result.route_id) == ("recommended", "B")


def test_all_routes_no_travel():
    result = recommend([score("A", none=40), score("B", none=10)])
    assert (result.status, result.route_id) == ("do_not_travel", "B")


def test_missing_forecast_is_not_recommended():
    assert recommend([score("A", 5, unknown=10), score("B", 9, severe=9)]).route_id == "B"
    result = recommend([score("A", unknown=10), score("B", none=10)])
    assert (result.status, result.route_id) == ("forecast_missing", None)


def test_reason_mentions_the_time_cost():
    result = recommend([score("A", 10, severe=10), score("B", 11.5)])
    assert "1 h 30 min longer than the fastest" in result.reason
