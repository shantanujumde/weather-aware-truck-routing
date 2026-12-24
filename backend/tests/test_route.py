import pytest

from trips.route import (
    Route,
    checkpoint_miles,
    coverage,
    miles_between,
    overlap,
    road_labels,
)


def straight_route(lat=40.0, miles=100.0, points=11):
    return Route.build(
        points=[(lat, -100 + i * 0.2) for i in range(points)],
        length_miles=miles,
        # The first half takes three times as long as the second.
        progress=[(0, 0), (points // 2, 5400), (points - 1, 7200)],
    )


def test_distance_matches_a_known_value():
    # Chicago to Denver is about 920 miles in a straight line.
    assert miles_between((41.88, -87.63), (39.74, -104.99)) == pytest.approx(920, abs=5)


def test_arrival_time_follows_the_provider_not_an_average_speed():
    route = straight_route()
    assert route.length_miles == pytest.approx(100)
    assert route.seconds_at(50) == pytest.approx(5400)
    assert route.seconds_at(75) == pytest.approx(6300)
    assert route.mile_at(5400) == pytest.approx(50)


@pytest.mark.parametrize(
    ("length", "interval", "expected"),
    [
        (60, 25, [0, 25, 50, 60]),
        (50, 25, [0, 25, 50]),
        (50.5, 25, [0, 25, 50.5]),
        (4, 10, [0, 4]),
        (0.4, 10, [0, 0.4]),
    ],
)
def test_checkpoints_include_both_ends(length, interval, expected):
    assert checkpoint_miles(length, interval) == expected


@pytest.mark.parametrize("interval", [10, 25, 50])
def test_coverage_adds_up_to_the_route(interval):
    spans = coverage(checkpoint_miles(333.3, interval))
    assert sum(end - start for start, end in spans) == pytest.approx(333.3)


def test_slice_starts_and_ends_at_the_requested_miles():
    route = straight_route()
    part = route.slice(15, 35)
    assert part[0] == route.point_at(15)
    assert part[-1] == route.point_at(35)
    assert len(part) == 4


def test_overlap():
    assert overlap(straight_route(), straight_route()) == 1
    assert overlap(straight_route(lat=40), straight_route(lat=42)) == 0


def test_road_labels_follow_the_drive_and_stay_different():
    def on(**miles):
        return Route([], [], [], [], miles)

    first = on(I276=300, I70=900, US6=20, I15=500)
    second = on(I276=300, I70=800, I15=500, I25=200)
    assert road_labels([first, second]) == [["I276", "I70", "I15"], ["I70", "I15", "I25"]]
