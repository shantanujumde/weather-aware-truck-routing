from trips.driver_rest import HOUR, elapsed_seconds, rest_stops


def kinds(hours):
    return [(s.driving_seconds / HOUR, s.kind) for s in rest_stops(hours * HOUR)]


def test_no_stop_when_the_trip_ends_at_the_limit():
    assert kinds(8) == []
    assert kinds(11) == [(8, "break")]


def test_long_trip_repeats_the_pattern():
    assert kinds(20) == [(8, "break"), (11, "sleep"), (19, "break")]


def test_rest_can_be_switched_off():
    assert rest_stops(40 * HOUR, enabled=False) == []


def test_elapsed_time_includes_only_finished_rest():
    stops = rest_stops(16 * HOUR)
    assert elapsed_seconds(8 * HOUR, stops) == 8 * HOUR
    assert elapsed_seconds(9 * HOUR, stops) == 9.5 * HOUR
    assert elapsed_seconds(11 * HOUR, stops) == 11.5 * HOUR
    assert elapsed_seconds(16 * HOUR, stops) == 26.5 * HOUR
