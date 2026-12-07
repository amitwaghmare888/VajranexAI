"""Dashboard KPIs over time: pure functions over rows the dashboard service loaded.

Every KPI is an "as of t" count. The value is its count now, `previous` its count at the start
of the period (so the delta is the change over a period of the chosen length) and the series
its count at the end of each sparkline bucket (the last point is the value).
"""

from bisect import bisect_right
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

AsOf = Callable[[datetime], int]

# Range -> (period days, days per sparkline point); at most 30 points.
RANGES: dict[str, tuple[int, int]] = {"7d": (7, 1), "30d": (30, 1), "90d": (90, 3), "all": (0, 1)}


@dataclass(frozen=True, slots=True)
class Kpi:
    value: int
    previous: int
    series: list[int]

    @property
    def delta(self) -> int:
        return self.value - self.previous


@dataclass(frozen=True, slots=True)
class RunOutcome:
    """What a succeeded investigation run concluded about its case."""

    case_id: str
    finished_at: datetime
    high_risk: bool
    confirmed_claims: int


def bucket_ends(now: datetime, days: int, step: int) -> list[datetime]:
    """End of each sparkline bucket, oldest first; the last one is `now`."""
    points = days // step
    return [now - timedelta(days=step * (points - 1 - i)) for i in range(points)]


def kpi(as_of: AsOf, now: datetime, days: int, step: int) -> Kpi:
    """The KPI now, at the period start and at every bucket end."""
    return Kpi(
        value=as_of(now),
        previous=as_of(now - timedelta(days=days)),
        series=[as_of(t) for t in bucket_ends(now, days, step)],
    )


def counter(times: Iterable[datetime]) -> AsOf:
    """Number of events at or before t."""
    ordered = sorted(times)
    return lambda t: bisect_right(ordered, t)


def latest_sum(runs: Sequence[RunOutcome], value: Callable[[RunOutcome], int]) -> AsOf:
    """Sum of `value` over each case's latest run finished at or before t."""
    ordered = sorted(runs, key=lambda r: r.finished_at)

    def as_of(t: datetime) -> int:
        # ponytail: rescans the runs per point (at most 32 points); index by time if runs
        # reach the tens of thousands.
        latest: dict[str, RunOutcome] = {}
        for run in ordered:
            if run.finished_at > t:
                break
            latest[run.case_id] = run
        return sum(value(r) for r in latest.values())

    return as_of


def link_times(case_sets: Iterable[set[str]], created: dict[str, datetime]) -> list[datetime]:
    """When each identifier became a cross-case link: the creation time of its second case."""
    times = []
    for case_ids in case_sets:
        ordered = sorted(created[c] for c in case_ids if c in created)
        if len(ordered) > 1:
            times.append(ordered[1])
    return times
