"""Summarize analysis-certified ordering directions on a named cap domain.

This module does not construct the inverse frontiers, test strict boundaries,
or infer a crossing from a cap grid. It classifies the directions already
verified for each entrant/domain by the analysis code.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

ORDERING_MODES = (
    "mean_advantage_only",
    "median_advantage_only",
    "reversal_finite",
    "reversal_needs_unreachability",
    "no_strict_ordering",
    "unresolved",
)


@dataclass(frozen=True)
class Directions:
    entrant: str
    mean_fewer: bool   # both finite at at least one cap, strictly fewer for mean
    median_fewer: bool
    mean_only_reachable: bool   # at least one cap with K_mean finite, K_median infinite
    median_only_reachable: bool
    resolved: bool = True       # directions known over the entire specified domain

    def mode(self) -> str:
        if not self.resolved:
            return "unresolved"
        mean_advantage = self.mean_fewer or self.mean_only_reachable
        median_advantage = self.median_fewer or self.median_only_reachable
        if mean_advantage and median_advantage:
            if self.mean_fewer and self.median_fewer:
                return "reversal_finite"
            return "reversal_needs_unreachability"
        if mean_advantage:
            return "mean_advantage_only"
        if median_advantage:
            return "median_advantage_only"
        return "no_strict_ordering"


def mode_counts(entrant_ids: Iterable[str], data: Iterable[Directions]) -> dict[str, int]:
    ids = tuple(entrant_ids)
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("need a nonempty cohort of distinct entrants")
    expected, seen = frozenset(ids), set()
    counts: Counter[str] = Counter()
    for d in data:
        if d.entrant not in expected:
            raise ValueError(f"unknown entrant {d.entrant!r}")
        if d.entrant in seen:
            raise ValueError(f"duplicate ordering record for {d.entrant!r}")
        if not all(type(flag) is bool for flag in (d.mean_fewer, d.median_fewer,
                   d.mean_only_reachable, d.median_only_reachable, d.resolved)):
            raise ValueError(f"ordering flags must be booleans: {d!r}")
        seen.add(d.entrant)
        counts[d.mode()] += 1
    if expected != seen:
        raise ValueError(f"missing {len(expected - seen)} ordering records")
    return {m: counts[m] for m in ORDERING_MODES}
