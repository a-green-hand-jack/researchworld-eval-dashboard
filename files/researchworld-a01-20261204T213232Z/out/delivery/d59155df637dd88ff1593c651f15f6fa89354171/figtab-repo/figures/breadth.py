"""Display summaries for certified minimum-breadth cases; no optimizers here."""

from collections import Counter
from dataclasses import dataclass
from enum import Enum
from fractions import Fraction
from typing import Iterable, Sequence


class Status(str, Enum):
    FINITE = "finite"
    UNREACHABLE = "unreachable"
    UNRESOLVED = "unresolved"


@dataclass(frozen=True)
class Outcome:
    status: Status
    k: int | None = None
    lower: int | None = None
    upper: int | None = None

    def __post_init__(self):
        if self.status == Status.FINITE:
            if type(self.k) is not int or self.k < 0 or (self.lower, self.upper) != (None, None):
                raise ValueError(f"Expected a certified nonnegative breadth: {self}")
        elif self.status == Status.UNREACHABLE:
            if (self.k, self.lower, self.upper) != (None, None, None):
                raise ValueError(f"Nonfinite outcome must have no numeric breadth: {self}")
        elif self.status == Status.UNRESOLVED:
            if self.k is not None or any(
                b is not None and (type(b) is not int or b < 0) for b in (self.lower, self.upper)
            ):
                raise ValueError(f"Invalid unresolved bounds: {self}")
            if self.upper is not None and (self.lower or 0) >= self.upper:
                raise ValueError(f"Unresolved bounds must not intersect at an exact optimum: {self}")
        else:
            raise ValueError(f"Unknown optimization status: {self.status!r}")

    @property
    def finite_interval(self) -> tuple[int, int] | None:
        if self.k is not None:
            return self.k, self.k
        if self.upper is not None:
            return self.lower or 0, self.upper
        return None

    def interval(self, m: int) -> tuple[int, int]:
        # m+1 is an internal sentinel for infinity, never a plotted breadth.
        if self.status == Status.UNREACHABLE:
            return m + 1, m + 1
        return self.finite_interval or (self.lower or 0, m + 1)


RULES = ("mean", "median", "borda")


@dataclass(frozen=True)
class Case:
    # Board and setting are scoped by the adapter, not silently pooled here.
    entrant: str
    rule: str
    cap: Fraction  # in points on the reported scale, not fractions of the score range
    outcome: Outcome


class Pair(str, Enum):
    LEFT_FEWER = "left_fewer"
    FINITE_TIE = "finite_tie"
    RIGHT_FEWER = "right_fewer"
    LEFT_ONLY = "left_only"
    RIGHT_ONLY = "right_only"
    NEITHER = "neither"
    UNRESOLVED = "unresolved"


def compare(left: Outcome, right: Outcome) -> Pair:
    if Status.UNRESOLVED in (left.status, right.status):
        a, b = left.finite_interval, right.finite_interval
        if a is not None and right.status == Status.UNREACHABLE:
            return Pair.LEFT_ONLY
        if b is not None and left.status == Status.UNREACHABLE:
            return Pair.RIGHT_ONLY
        if a is not None and b is not None:
            if a[1] < b[0]:
                return Pair.LEFT_FEWER
            if b[1] < a[0]:
                return Pair.RIGHT_FEWER
        return Pair.UNRESOLVED
    if left.k is None:
        return Pair.NEITHER if right.k is None else Pair.RIGHT_ONLY
    if right.k is None:
        return Pair.LEFT_ONLY
    if left.k < right.k:
        return Pair.LEFT_FEWER
    if left.k > right.k:
        return Pair.RIGHT_FEWER
    return Pair.FINITE_TIE


@dataclass(frozen=True)
class Reachability:
    # Counts (not probabilities) for each k=0,…,m.
    certified: tuple[int, ...]
    possible: tuple[int, ...]
    n: int

    @property
    def unreachable(self):
        return self.n - self.possible[-1]

    @property
    def undetermined_at_full_budget(self):
        return self.possible[-1] - self.certified[-1]

    @property
    def has_band(self):
        return self.possible != self.certified


class Panel:
    """One board/setting/cohort, with a fixed roster across rules and caps."""

    def __init__(
        self,
        task_count: int,
        entrants: Sequence[str],
        caps: Sequence[Fraction],
        cases: Iterable[Case],
    ):
        if type(task_count) is not int or task_count < 1:
            raise ValueError("Task count must be a positive integer")
        self.m = task_count
        self.entrants = tuple(entrants)
        self.caps = tuple(caps)
        if (
            not self.entrants
            or any(not isinstance(e, str) or not e.strip() for e in self.entrants)
            or len(set(self.entrants)) != len(self.entrants)
        ):
            raise ValueError("Declared cohort must contain unique, nonempty entrant IDs")
        if (
            not self.caps
            or tuple(sorted(set(self.caps))) != self.caps
            or any(not isinstance(c, Fraction) or c < 0 for c in self.caps)
        ):
            raise ValueError("Expected an increasing sequence of distinct nonnegative exact caps")

        expected = {(e, r, d) for e in self.entrants for r in RULES for d in self.caps}
        rows = {}
        for case in cases:
            key = (case.entrant, case.rule, case.cap)
            if key not in expected:
                raise ValueError(f"Unexpected {key!r} in scoped case data")
            if key in rows:
                raise ValueError(f"Duplicate certified case {key!r}")
            if any(b is not None and b > self.m
                   for b in (case.outcome.k, case.outcome.lower, case.outcome.upper)):
                raise ValueError(f"Breadth bound exceeds task count for {key!r}")
            rows[key] = case.outcome
        if missing := expected.difference(rows):
            raise ValueError(f"Missing {len(missing)} cases; example: {min(missing)!r}")
        # Check that there is at least one nonincreasing sequence compatible
        # with all certified intervals, including across unresolved optima.
        for e in self.entrants:
            for r in RULES:
                prev = self.m + 1
                for d in self.caps:
                    lo, hi = rows[e, r, d].interval(self.m)
                    prev = min(prev, hi)
                    if lo > prev:
                        raise ValueError(f"Increased certified breadth at a larger cap: {e}, {r}, {d}")
        self._rows = rows

    def reachability(self, rule: str, cap: Fraction) -> Reachability:
        outcomes = [self._rows[e, rule, cap] for e in self.entrants]
        lower_hist, upper_hist = Counter(), Counter()
        for out in outcomes:
            lo, hi = out.interval(self.m)
            lower_hist[lo] += 1
            upper_hist[hi] += 1
        lo_count = hi_count = 0
        definite, possible = [], []
        for k in range(self.m + 1):
            # U <= k proves reachability; L <= k does not rule it out.
            lo_count += upper_hist[k]
            hi_count += lower_hist[k]
            definite.append(lo_count)
            possible.append(hi_count)
        return Reachability(tuple(definite), tuple(possible), len(outcomes))

    def paired(self, left: str, right: str, cap: Fraction) -> dict[Pair, int]:
        if left == right:
            raise ValueError("Paired comparison requires different rules")
        counts = Counter(
            compare(self._rows[e, left, cap], self._rows[e, right, cap])
            for e in self.entrants
        )
        return {kind: counts[kind] for kind in Pair}
