"""Display aggregation for validated strict-first case records; no solver code."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from itertools import combinations
from typing import Literal

Rule = Literal["mean", "median", "borda"]
Status = Literal["finite", "impossible", "unresolved"]
RULES: tuple[Rule, ...] = ("mean", "median", "borda")
PAIR_OUTCOMES = (
    "left_only_reachable",
    "left_fewer_tasks",
    "equal_finite",
    "right_fewer_tasks",
    "right_only_reachable",
    "both_impossible",
    "unresolved",
)


@dataclass(frozen=True)
class Budget:
    """Rendering adapter output for one target/rule under one fixed setting.

    `tasks` is the proved minimum for `finite`; otherwise it must be absent.
    An `unresolved` case may have a certified integer lower bound `lb` or a
    replayed feasible support's breadth `ub`. In particular a verified
    all-task win yields `ub=m` even if the minimum is unresolved. An observed
    all-task failure is `impossible`, not an unresolved lower bound of m+1.
    """

    status: Status
    tasks: int | None = None
    lb: int | None = None
    ub: int | None = None

    def validate(self, m: int) -> None:
        if self.status == "finite":
            if type(self.tasks) is not int or not 0 <= self.tasks <= m:
                raise ValueError(f"invalid finite task count: {self.tasks!r} for m={m}")
        elif self.status not in ("impossible", "unresolved") or self.tasks is not None:
            raise ValueError(f"invalid nonfinite case: {self!r}")
        if self.status == "unresolved":
            for bound in (self.lb, self.ub):
                if bound is not None and (type(bound) is not int or not 0 <= bound <= m):
                    raise ValueError(f"invalid task bound: {bound!r} for m={m}")
            if self.ub is not None and (self.lb or 0) >= self.ub:
                raise ValueError(f"inconsistent or already exact task bounds: {self!r}")
        elif (self.lb, self.ub) != (None, None):
            raise ValueError(f"bounds are only used for unresolved cases: {self!r}")


@dataclass(frozen=True)
class Case:
    entrant: str
    rule: Rule
    budget: Budget


@dataclass(frozen=True)
class Curve:
    reach: tuple[int, ...]      # certified reachable count indexed by k=0,...,m
    possible: tuple[int, ...]   # upper bound on reachable count, same k index
    impossible: int
    unresolved: int
    n: int


def paired_outcome(left: Budget, right: Budget) -> str:
    """Disjoint display categories, in particular finite ties != joint failure."""
    if "unresolved" in (left.status, right.status):
        return "unresolved"
    if left.status == right.status == "impossible":
        return "both_impossible"
    if right.status == "impossible":
        return "left_only_reachable"
    if left.status == "impossible":
        return "right_only_reachable"
    assert left.tasks is not None and right.tasks is not None
    if left.tasks < right.tasks:
        return "left_fewer_tasks"
    if right.tasks < left.tasks:
        return "right_fewer_tasks"
    return "equal_finite"


class Panel:
    """One board/cohort/setting/cap cell, with the same entrants across rules.

    Require the roster key explicitly rather than inferring it from available
    cases: silent row loss even across all three rules corrupts denominators.
    """

    def __init__(self, m: int, entrant_ids: Sequence[str], cases: Iterable[Case]):
        ids = tuple(entrant_ids)
        if type(m) is not int or m < 1:
            raise ValueError("positive integer task count required")
        if not ids or any(not isinstance(e, str) or not e.strip() for e in ids):
            raise ValueError("nonempty entrant cohort with nonempty stable IDs required")
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate cohort ID")
        expected = {(e, r) for e in ids for r in RULES}
        index: dict[tuple[str, Rule], Budget] = {}
        for case in cases:
            key = (case.entrant, case.rule)
            if key in index:
                raise ValueError(f"duplicate case {key!r}")
            if key not in expected:
                raise ValueError(f"unexpected case {key!r}")
            case.budget.validate(m)
            index[key] = case.budget
        if missing := expected.difference(index):
            raise ValueError(f"missing {len(missing)} cases, first: {min(missing)!r}")
        self.m = m
        self.ids = frozenset(ids)
        self._index = index

    @property
    def n(self) -> int:
        return len(self.ids)

    def curve(self, rule: Rule) -> Curve:
        budgets = [self._index[(e, rule)] for e in self.ids]
        proven, possible = Counter(), Counter()
        for b in budgets:
            if b.status == "finite":
                proven[b.tasks] += 1
                possible[b.tasks] += 1
            elif b.status == "unresolved":
                possible[b.lb or 0] += 1
                if b.ub is not None:
                    proven[b.ub] += 1
        lo, hi = [], []
        n_lo = n_hi = 0
        for k in range(self.m + 1):
            n_lo += proven[k]
            n_hi += possible[k]
            lo.append(n_lo)
            hi.append(n_hi)
        return Curve(
            tuple(lo), tuple(hi),
            sum(b.status == "impossible" for b in budgets),
            sum(b.status == "unresolved" for b in budgets),
            self.n,
        )

    def paired_counts(self) -> dict[tuple[Rule, Rule], dict[str, int]]:
        comparisons = {}
        for left, right in combinations(RULES, 2):
            counts = dict.fromkeys(PAIR_OUTCOMES, 0)
            for entrant in self.ids:
                counts[paired_outcome(self._index[entrant, left], self._index[entrant, right])] += 1
            comparisons[(left, right)] = counts
        return comparisons


@dataclass(frozen=True)
class BoardRow:
    name: str
    cells: Sequence[Panel]
