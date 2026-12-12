"""Validated display records for the primary matched-cohort comparison.

These functions aggregate certified outputs; they do not certify or solve cases.
A source-specific adapter is separate from the display contract.
"""

from collections import Counter
from dataclasses import dataclass
from itertools import combinations
from typing import Literal

Rules = Literal["mean", "median", "borda"]
Status = Literal["optimal", "unreachable", "unresolved"]
RULES: tuple[Rules, ...] = ("mean", "median", "borda")
PAIR_FIELDS = ("a_fewer", "tie", "b_fewer", "a_only", "b_only", "neither", "unresolved")


@dataclass(frozen=True)
class Board:
    key: str
    title: str
    tasks: int
    budget_unit: str  # plural, e.g. subjects
    matched: tuple[str, ...]

    def __post_init__(self):
        if not all((self.key, self.title, self.budget_unit)):
            raise ValueError("board key, title, and task-unit label are required")
        if type(self.tasks) is not int or self.tasks <= 0:
            raise ValueError(f"{self.key}: tasks must be a positive integer")
        if not self.matched or not all(isinstance(x, str) and x for x in self.matched):
            raise ValueError(f"{self.key}: nonempty matched entrant IDs required")
        if len(set(self.matched)) != len(self.matched):
            raise ValueError(f"{self.key}: duplicate IDs in matched cohort")


@dataclass(frozen=True)
class Case:
    board: str
    entrant: str
    cap: int  # integer score points on [0, 100], not fractions of headroom
    rule: Rules
    status: Status
    k: int | None = None


def pair_outcome(left, right):
    """A paired comparison of two certified results, without a cohort assumption."""
    if "unresolved" in (left.status, right.status):
        return "unresolved"
    if left.k is None and right.k is None:
        return "neither"
    if left.k is None:
        return "b_only"
    if right.k is None:
        return "a_only"
    if left.k < right.k:
        return "a_fewer"
    if left.k > right.k:
        return "b_fewer"
    return "tie"


class Primary:
    """Complete, nonduplicated cross-product of boards, matched IDs, caps and rules."""

    def __init__(self, boards, caps, cases):
        self.boards = tuple(boards)
        self.caps = tuple(caps)
        if not self.caps or any(type(c) is not int or not 0 <= c <= 100 for c in self.caps):
            raise ValueError("additive display caps must be integer score points in [0, 100]")
        if tuple(sorted(set(self.caps))) != self.caps:
            raise ValueError("caps must be sorted and unique")
        by_key = {b.key: b for b in self.boards}
        if len(by_key) != len(self.boards) or not by_key:
            raise ValueError("nonempty, unique board keys required")
        membership = {b.key: set(b.matched) for b in self.boards}
        index = {}
        for r in cases:
            if r.board not in by_key or r.entrant not in membership[r.board]:
                raise ValueError(f"case outside displayed matched cohort: {r}")
            if type(r.cap) is not int or r.cap not in self.caps or r.rule not in RULES:
                raise ValueError(f"case outside declared cap grid or rule set: {r}")
            if r.status == "optimal":
                if type(r.k) is not int or not 1 <= r.k <= by_key[r.board].tasks:
                    raise ValueError(f"invalid K for matched case (baseline leaders excluded): {r}")
                if r.cap == 0:
                    raise ValueError(f"matched target cannot win without improvement: {r}")
            elif r.status not in ("unreachable", "unresolved") or r.k is not None:
                raise ValueError(f"unknown status or supplied K without certified minimum: {r}")
            key = (r.board, r.entrant, r.cap, r.rule)
            if key in index:
                raise ValueError(f"duplicate case: {key}")
            index[key] = r
        for b in self.boards:
            for entrant in b.matched:
                for rule in RULES:
                    last = b.tasks + 1  # comparison sentinel only, never a plotted cost
                    for cap in self.caps:
                        key = (b.key, entrant, cap, rule)
                        if key not in index:
                            raise ValueError(f"missing matched case: {key}")
                        case = index[key]
                        if case.status == "unresolved":
                            continue
                        cur = case.k if case.status == "optimal" else b.tasks + 1
                        if cur > last:
                            raise ValueError(f"certified costs increase with additive cap: {key}")
                        last = cur
        self._index = index

    def case(self, b, entrant, cap, rule):
        return self._index[b.key, entrant, cap, rule]

    def curve(self, b, cap, rule):
        """Return certified successes by k, plus the separate unresolved count."""
        ks = Counter()
        unresolved = 0
        for entrant in b.matched:
            case = self.case(b, entrant, cap, rule)
            if case.status == "optimal":
                ks[case.k] += 1
            elif case.status == "unresolved":
                unresolved += 1
        counts = [0]
        for k in range(1, b.tasks + 1):
            counts.append(counts[-1] + ks[k])
        return counts, unresolved

    def pair(self, b, cap, a, c):
        """Seven mutually exclusive outcomes; neither means both *proved* impossible."""
        if a == c:
            raise ValueError("provide two different rules")
        out = dict.fromkeys(PAIR_FIELDS, 0)
        for entrant in b.matched:
            left, right = (self.case(b, entrant, cap, rule) for rule in (a, c))
            out[pair_outcome(left, right)] += 1
        return out

    def source_counts(self):
        """Machine-readable values behind all displayed curves and paired summaries."""
        for b in self.boards:
            n = len(b.matched)
            for cap in self.caps:
                curves = {}
                for rule in RULES:
                    counts, unknown = self.curve(b, cap, rule)
                    curves[rule] = dict(reachable=counts, unresolved=unknown,
                                        unreachable_at_all_tasks=n - counts[-1] - unknown)
                pairs = {f"{a}:{c}": self.pair(b, cap, a, c) for a, c in combinations(RULES, 2)}
                yield dict(board=b.key, cap_score_points=cap, denominator=n,
                           tasks=b.tasks, curves=curves, pairs=pairs)
