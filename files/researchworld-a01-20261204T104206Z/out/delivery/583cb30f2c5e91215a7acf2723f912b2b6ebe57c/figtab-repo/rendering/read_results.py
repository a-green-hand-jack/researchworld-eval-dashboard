"""Read canonical analysis JSONL, verifying alignment before rendering.

This is an adapter to analysis's result contract. No optimization or replay
is performed here. Paths in errors identify the exact input that is missing
or inconsistent; the generator must not silently recover from such errors.
"""

from __future__ import annotations

import gzip
import json
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from .evidence import RULES, Budget, Panel, Status


MAIN_CAP_POINTS = (2, 5, 10)
PRIMARY_CAP_POINTS = (1, 2, 5, 10, 20)
CHECK_CAP_POINTS = (0, 100)
EXTENSION_CAP_POINTS = (30, 50)
DOMAINS = ("0_20", "0_100")


def _records(path: Path) -> Iterator[tuple[int, dict]]:
    with gzip.open(path, "rt", encoding="utf-8") as source:
        for line_no, line in enumerate(source, 1):
            try:
                result = json.loads(line, parse_float=Decimal)
                if not isinstance(result, dict):
                    raise ValueError("expected one JSON object per line")
            except ValueError as exc:
                raise ValueError(f"{path}:{line_no}: {exc}") from exc
            yield line_no, result


@dataclass(frozen=True)
class Entrant:
    id: str
    matched: bool
    ranks: Mapping[str, int]


def entrants(path: Path) -> dict[str, Entrant]:
    out: dict[str, Entrant] = {}
    for line_no, row in _records(path):
        try:
            id_, matched, ranks = row["id"], row["matched"], row["ranks"]
            if not isinstance(id_, str) or not id_ or id_ in out:
                raise ValueError(f"empty, invalid or duplicate entrant ID: {id_!r}")
            if type(matched) is not bool or not isinstance(ranks, dict) or set(ranks) != set(RULES):
                raise ValueError(f"invalid matched flag or baseline ranks for {id_}")
            if any(type(n) is not int or n < 1 for n in ranks.values()):
                raise ValueError(f"invalid competition rank for {id_}")
            if matched != (1 < min(ranks.values()) <= 20):
                raise ValueError(f"matched flag disagrees with competition ranks for {id_}")
            out[id_] = Entrant(id_, matched, ranks)
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"{path}:{line_no}: {exc}") from exc
    if not out or not any(e.matched for e in out.values()):
        raise ValueError(f"{path}: missing roster or fixed matched cohort")
    # Validate competition ranking, including ties, without sorting or
    # recalculating score aggregates.
    for rule in RULES:
        rank = 1
        multiplicities = Counter(e.ranks[rule] for e in out.values())
        for value, count in sorted(multiplicities.items()):
            if value != rank:
                raise ValueError(f"{path}: {rule} ranks are not competition ranks (expected {rank})")
            rank += count
    return out


def primary(
    path: Path, *, roster: Mapping[str, Entrant], task_count: int,
) -> dict[int, Panel]:
    """Validate and return the complete full-roster primary panels."""
    by_cap: dict[int, dict[str, dict[str, Budget]]] = {}
    grid = set(PRIMARY_CAP_POINTS + CHECK_CAP_POINTS + EXTENSION_CAP_POINTS)
    for line_no, row in _records(path):
        try:
            id_, rule, cap = row["id"], row["rule"], row["cap"]
            if type(cap) not in (int, Decimal) or cap not in grid:
                raise ValueError(f"unexpected additive cap in points: {cap!r}")
            if id_ not in roster or rule not in RULES:
                raise ValueError(f"unknown entrant/rule: {id_!r}/{rule!r}")
            group = by_cap.setdefault(int(cap), {r: {} for r in RULES})[rule]
            if id_ in group:
                raise ValueError(f"duplicate case for {id_}/{rule}/{cap}")
            status, k = row["status"], row["k"]
            if status == "optimal":
                group[id_] = Budget(Status.FINITE, k)
            elif status == "unreachable":
                group[id_] = Budget(Status.IMPOSSIBLE, k)
            else:
                raise ValueError(f"uncertified case for {id_}/{rule}/{cap}: {status!r}")
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"{path}:{line_no}: {exc}") from exc
    required = set(PRIMARY_CAP_POINTS + CHECK_CAP_POINTS)
    if missing := required - set(by_cap):
        raise ValueError(f"{path}: missing required additive caps {sorted(missing)!r}")
    panels = {cap: Panel(task_count, tuple(roster), by_cap[cap]) for cap in sorted(by_cap)}
    for rule in RULES:
        leaders = {id_ for id_, e in roster.items() if e.ranks[rule] == 1}
        incumbent = next(iter(leaders)) if len(leaders) == 1 else None
        for id_ in roster:
            previous_budget = task_count + 1
            for cap, panel in panels.items():
                k = panel.cases[rule][id_].tasks
                if (k == 0) != (id_ == incumbent) or (cap == 0 and k not in (None, 0)):
                    raise ValueError(f"{path}: inconsistent zero-budget case {id_}/{rule}/{cap}")
                comparison = k if k is not None else task_count + 1  # internal ordering only
                if comparison > previous_budget:
                    raise ValueError(f"{path}: budget increases for {id_}/{rule} at {cap} points")
                previous_budget = comparison
    return panels


def select(panel: Panel, ids: Sequence[str]) -> Panel:
    return Panel(panel.task_count, tuple(ids), {
        rule: {id_: budgets[id_] for id_ in ids} for rule, budgets in panel.cases.items()
    })


@dataclass(frozen=True)
class Directions:
    mean_better: bool
    median_better: bool
    mean_finite_better: bool
    median_finite_better: bool
    mean_only: bool
    median_only: bool

    def __post_init__(self) -> None:
        if any(type(v) is not bool for v in vars(self).values()):
            raise ValueError("expected boolean per-entrant ordering flags")
        if self.mean_better != (self.mean_finite_better or self.mean_only):
            raise ValueError("mean ordering and reachability flags disagree")
        if self.median_better != (self.median_finite_better or self.median_only):
            raise ValueError("median ordering and reachability flags disagree")


def inverse(path: Path, *, matched_ids: Sequence[str]) -> dict[str, dict[str, Directions]]:
    """Read owner-computed interval flags, without rounding or re-solving caps."""
    out: dict[str, dict[str, Directions]] = {key: {} for key in DOMAINS}
    expected = set(matched_ids)
    for line_no, row in _records(path):
        try:
            id_, domains = row["id"], row["domains"]
            if id_ not in expected or id_ in out[DOMAINS[0]]:
                raise ValueError(f"unexpected or duplicate entrant ID: {id_!r}")
            if not isinstance(domains, dict) or set(domains) != set(DOMAINS):
                raise ValueError(f"expected exact flags for domains {DOMAINS}")
            for key in DOMAINS:
                out[key][id_] = Directions(**{f: domains[key][f] for f in Directions.__annotations__})
            narrow, full = (out[key][id_] for key in DOMAINS)
            for label, found in vars(narrow).items():
                if found and not getattr(full, label):
                    raise ValueError(f"ordering flag {label} in 0–20 not present in 0–100")
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"{path}:{line_no}: {exc}") from exc
    if missing := expected - set(out[DOMAINS[0]]):
        raise ValueError(f"{path}: {len(missing)} matched entrants missing, e.g. {sorted(missing)[:4]!r}")
    return out
