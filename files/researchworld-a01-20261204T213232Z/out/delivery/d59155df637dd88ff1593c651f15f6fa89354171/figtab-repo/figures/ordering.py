"""Summarize analysis-certified mean/median ordering intervals for display."""

from collections import Counter
from dataclasses import dataclass, replace
from enum import Enum
from fractions import Fraction
from typing import Mapping, Sequence

from .breadth import Pair


@dataclass(frozen=True)
class CapDomain:
    end: Fraction
    step: Fraction | None = None  # None for a continuous interval

    def __post_init__(self):
        if not isinstance(self.end, Fraction) or self.end <= 0:
            raise ValueError("Expected an exact positive terminal cap")
        if self.step is not None and (
            not isinstance(self.step, Fraction) or self.step <= 0 or self.end % self.step
        ):
            raise ValueError("Closed cap lattice must contain the terminal cap")


@dataclass(frozen=True)
class Band:
    lo: Fraction
    hi: Fraction
    left_closed: bool
    right_closed: bool
    state: Pair  # LEFT = mean, RIGHT = median

    def __post_init__(self):
        if not isinstance(self.lo, Fraction) or not isinstance(self.hi, Fraction):
            raise ValueError("Use exact cap boundaries")
        if self.lo < 0 or self.lo > self.hi or (
            self.lo == self.hi and not (self.left_closed and self.right_closed)
        ):
            raise ValueError(f"Empty or negative cap interval: {self!r}")
        if not isinstance(self.state, Pair):
            raise ValueError(f"Unknown cap relation: {self.state!r}")

    def within(self, end: Fraction) -> 'Band | None':
        if self.lo > end or (self.lo == end and not self.left_closed):
            return None
        if self.hi > end:
            return replace(self, hi=end, right_closed=True)
        return self


class History(str, Enum):
    FINITE_REVERSAL = "reversal_with_both_reachable_witnesses"
    ONE_SIDED_REVERSAL = "reversal_needing_one_sided_witness"
    MEAN_ONLY_DIRECTION = "strict_mean_advantage_only"
    MEDIAN_ONLY_DIRECTION = "strict_median_advantage_only"
    NO_STRICT_DIRECTION = "no_strict_advantage"
    UNRESOLVED = "unresolved"


def classify(bands: Sequence[Band]) -> History:
    states = {b.state for b in bands}
    finite = Pair.LEFT_FEWER in states and Pair.RIGHT_FEWER in states
    mean = Pair.LEFT_FEWER in states or Pair.LEFT_ONLY in states
    median = Pair.RIGHT_FEWER in states or Pair.RIGHT_ONLY in states
    if finite:
        return History.FINITE_REVERSAL
    if Pair.UNRESOLVED in states:
        # A strict direction, or a both-finite witness for a known direction,
        # might still be hidden inside an unclassified interval.
        return History.UNRESOLVED
    if mean and median:
        return History.ONE_SIDED_REVERSAL
    if mean:
        return History.MEAN_ONLY_DIRECTION
    if median:
        return History.MEDIAN_ONLY_DIRECTION
    return History.NO_STRICT_DIRECTION


class OrderingBoard:
    """One matched cohort of complete, correctly paired cap histories."""

    def __init__(self, name: str, domain: CapDomain, cohort: Sequence[str], rows: Mapping[str, Sequence[Band]]):
        self.name = name
        self.domain = domain
        self.cohort = tuple(cohort)
        if not self.cohort or len(set(self.cohort)) != len(self.cohort) or set(self.cohort) != set(rows):
            raise ValueError("Exact-cap histories must cover the declared cohort once")
        self.rows = {e: tuple(sorted(rows[e], key=lambda b: (b.lo, b.hi))) for e in self.cohort}
        for entrant, seq in self.rows.items():
            if (not seq or seq[0].lo != 0 or not seq[0].left_closed or seq[-1].hi != domain.end
                    or not seq[-1].right_closed):
                raise ValueError(f"Cap history does not span the closed domain for {entrant!r}")
            if domain.step is not None:
                if any(b.lo % domain.step or b.hi % domain.step or not (b.left_closed and b.right_closed)
                       for b in seq):
                    raise ValueError(f"Expected closed lattice intervals for {entrant!r}")
            for a, b in zip(seq, seq[1:]):
                if domain.step is None:
                    joined = a.hi == b.lo and a.right_closed != b.left_closed
                else:
                    joined = a.hi + domain.step == b.lo
                if not joined:
                    raise ValueError(f"Overlapping or incomplete cap history for {entrant!r}: {a!r}, {b!r}")

    def rows_through(self, end: Fraction) -> dict[str, tuple[Band, ...]]:
        if not isinstance(end, Fraction) or not (0 <= end <= self.domain.end):
            raise ValueError(f"Cap window {end!r} outside exact domain")
        if self.domain.step is not None:
            end -= end % self.domain.step
        return {e: tuple(v for b in bands if (v := b.within(end)) is not None)
                for e, bands in self.rows.items()}

    def counts_through(self, end: Fraction) -> dict[History, int]:
        counts = Counter(classify(r) for r in self.rows_through(end).values())
        return {k: counts[k] for k in History}
