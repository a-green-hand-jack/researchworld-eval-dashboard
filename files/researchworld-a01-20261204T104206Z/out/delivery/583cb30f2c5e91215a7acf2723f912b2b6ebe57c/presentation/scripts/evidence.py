"""Presentation-only views of certified minimum task counts.

An input adapter maps the analysis owner's status and units to these types.
This module does not solve, replay, or infer an optimum from solver status.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Mapping, Sequence


class Status(Enum):
    FINITE = "finite"
    IMPOSSIBLE = "impossible"
    UNRESOLVED = "unresolved"


@dataclass(frozen=True)
class Budget:
    status: Status
    tasks: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.status, Status):
            raise ValueError(f"Unknown budget status: {self.status!r}")
        if self.status is Status.FINITE:
            if type(self.tasks) is not int or self.tasks < 0:
                raise ValueError(f"Not an integer finite budget: {self.tasks!r}")
        elif self.tasks is not None:
            raise ValueError(f"{self.status.value} is not a finite budget")


RULES = ("mean", "median", "borda")
RULE_NAMES = {"mean": "Mean", "median": "Median", "borda": "Borda"}


@dataclass(frozen=True)
class Panel:
    """One board, target cohort and cap/response scenario.

    Entrant IDs are the exact analysis identifiers, not display labels. All
    rules must have exactly the same entrants; no implicit inner join.
    """

    task_count: int
    entrants: Sequence[str]
    cases: Mapping[str, Mapping[str, Budget]]

    def __post_init__(self) -> None:
        if type(self.task_count) is not int or self.task_count <= 0:
            raise ValueError("The task count must be a positive integer")
        ids = set(self.entrants)
        if not ids or len(ids) != len(self.entrants):
            raise ValueError("The cohort must be nonempty with unique entrant IDs")
        if not all(isinstance(key, str) and key for key in ids):
            raise ValueError("Each entrant ID must be a nonempty string")
        if set(self.cases) != set(RULES):
            raise ValueError(f"Expected all three rules, got {list(self.cases)}")
        for rule, budgets in self.cases.items():
            if set(budgets) != ids:
                missing = sorted(ids - set(budgets))[:4]
                extra = sorted(set(budgets) - ids)[:4]
                raise ValueError(f"{rule} cohort mismatch: missing {missing!r}, extra {extra!r}")
            for entrant, budget in budgets.items():
                if budget.tasks is not None and budget.tasks > self.task_count:
                    raise ValueError(f"{rule}, {entrant}: K={budget.tasks} > m={self.task_count}")

    @property
    def size(self) -> int:
        return len(self.entrants)

    def require_exact(self) -> None:
        for rule, budgets in self.cases.items():
            unresolved = [entrant for entrant, b in budgets.items() if b.status is Status.UNRESOLVED]
            if unresolved:
                raise ValueError(f"{rule}: {len(unresolved)} unresolved budgets ({unresolved[:4]!r})")


@dataclass(frozen=True)
class Reachability:
    """Cumulative counts with an explicit unresolved denominator component."""

    reached: tuple[int, ...]
    impossible: int
    unresolved: int

    @property
    def size(self) -> int:
        return self.reached[-1] + self.impossible + self.unresolved


def reachability(panel: Panel, rule: str) -> Reachability:
    histogram = [0] * (panel.task_count + 1)
    impossible = unresolved = 0
    for budget in panel.cases[rule].values():
        if budget.tasks is not None:
            histogram[budget.tasks] += 1
        elif budget.status is Status.IMPOSSIBLE:
            impossible += 1
        else:
            unresolved += 1
    for k in range(1, len(histogram)):
        histogram[k] += histogram[k - 1]
    return Reachability(tuple(histogram), impossible, unresolved)


@dataclass(frozen=True)
class PairedCounts:
    only_left: int
    left_fewer_finite: int
    equal_finite: int
    right_fewer_finite: int
    only_right: int
    neither: int
    unresolved: int

    @property
    def total(self) -> int:
        return sum(vars(self).values())


def paired(panel: Panel, left_rule: str, right_rule: str) -> PairedCounts:
    """Partition entrants by paired finite costs and reachability.

    An unresolved case is not deleted or compared as an extended-real K.
    """
    if left_rule == right_rule:
        raise ValueError("The paired table compares distinct rules")
    counts = [0] * 7
    left, right = panel.cases[left_rule], panel.cases[right_rule]
    for entrant in panel.entrants:
        a, b = left[entrant], right[entrant]
        if Status.UNRESOLVED in (a.status, b.status):
            i = 6
        elif a.tasks is None:
            i = 5 if b.tasks is None else 4
        elif b.tasks is None:
            i = 0
        else:
            i = 1 if a.tasks < b.tasks else 3 if a.tasks > b.tasks else 2
        counts[i] += 1
    out = PairedCounts(*counts)
    if out.total != panel.size:
        raise ValueError("Paired counts do not partition the cohort")
    if not out.unresolved:
        concordant_finite = out.left_fewer_finite + out.equal_finite + out.right_fewer_finite
        for rule, only_rule in ((left_rule, out.only_left), (right_rule, out.only_right)):
            if reachability(panel, rule).reached[-1] != concordant_finite + only_rule:
                raise ValueError(f"Paired counts disagree with endpoint reachability for {rule}")
    return out
