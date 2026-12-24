"""Choose between routes in the brief's order of preference."""

from dataclasses import dataclass, field
from math import floor

from .risk import Risk


def whole_miles(miles: float) -> int:
    """Round halves up, as the frontend does. Python's round() would turn 262.5 into 262."""
    return floor(miles + 0.5)


@dataclass(frozen=True)
class RouteScore:
    route_id: str
    miles_by_level: dict[Risk, float]
    unknown_miles: float
    total_seconds: float
    average_risk: float = field(init=False)
    """Mile-weighted mean, from 0 (all Low) to 4 (all No Travel)."""

    def __post_init__(self):
        known = sum(self.miles_by_level.values())
        weighted = sum(level * miles for level, miles in self.miles_by_level.items())
        object.__setattr__(self, "average_risk", weighted / known if known else 0.0)

    def miles(self, level: Risk) -> float:
        return self.miles_by_level.get(level, 0.0)

    def ranking(self) -> tuple[int, int, float, float]:
        """Rounding lets near-identical routes tie, so the next preference can decide."""
        return (
            whole_miles(self.miles(Risk.SEVERE)),
            whole_miles(self.miles(Risk.HIGH)),
            round(self.average_risk, 1),
            self.total_seconds,
        )


@dataclass(frozen=True)
class Recommendation:
    status: str
    """"recommended", "do_not_travel" or "forecast_missing"."""
    route_id: str | None
    """The recommended route, or the least bad one when status is "do_not_travel"."""
    reason: str


def recommend(scores: list[RouteScore]) -> Recommendation:
    safe = [s for s in scores if s.miles(Risk.NO_TRAVEL) == 0 and s.unknown_miles == 0]
    if safe:
        ranked = sorted(safe, key=RouteScore.ranking)
        return Recommendation("recommended", ranked[0].route_id, _reason(ranked, scores))

    if any(s.miles(Risk.NO_TRAVEL) == 0 for s in scores):
        return Recommendation(
            "forecast_missing",
            None,
            "Part of the forecast is missing, so no route can be called safe. "
            "Choose an earlier departure or try again later.",
        )

    least_bad = min(scores, key=lambda s: (s.miles(Risk.NO_TRAVEL), *s.ranking()))
    return Recommendation(
        "do_not_travel",
        least_bad.route_id,
        "Every route crosses No Travel weather. "
        f"Route {least_bad.route_id} has the fewest No Travel miles "
        f"({whole_miles(least_bad.miles(Risk.NO_TRAVEL))}). Consider another departure time.",
    )


def _reason(ranked: list[RouteScore], scores: list[RouteScore]) -> str:
    best = ranked[0]
    if len(ranked) == 1:
        if len(scores) == 1:
            return "It is the only route found."
        return "It is the only route with a full forecast and no No Travel miles."

    second = ranked[1]
    a, b = best.ranking(), second.ranking()
    other = f"Route {second.route_id}"
    if a[0] != b[0]:
        text = f"Fewest Severe miles: {a[0]}, against {b[0]} on {other}."
    elif a[1] != b[1]:
        text = f"Fewest High miles: {a[1]}, against {b[1]} on {other}."
    elif a[2] != b[2]:
        text = f"Lowest average risk: {a[2]:.1f}, against {b[2]:.1f} on {other}."
    elif a[3] != b[3]:
        text = f"Weather risk matches {other}, and this route is {_duration(b[3] - a[3])} faster."
    else:
        text = f"It matches {other} on weather risk and travel time."

    extra = best.total_seconds - min(s.total_seconds for s in scores)
    if extra >= 60:
        text += f" It takes {_duration(extra)} longer than the fastest route."
    return text


def _duration(seconds: float) -> str:
    hours, minutes = divmod(max(round(seconds / 60), 1), 60)
    return " ".join(
        part for part in (f"{hours} h" * bool(hours), f"{minutes} min" * bool(minutes)) if part
    )
