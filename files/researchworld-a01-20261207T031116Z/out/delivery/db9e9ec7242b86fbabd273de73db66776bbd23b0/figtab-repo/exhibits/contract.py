"""Normalized presentation input for the signed primary audit, not an estimator."""

from dataclasses import dataclass
from itertools import product
import re


@dataclass(frozen=True)
class Board:
    key: str
    label: str
    short: str
    units: str
    d: int

    @property
    def limited_k(self) -> tuple[int, ...]:
        return tuple(sorted({1, (self.d + 9) // 10, (self.d + 3) // 4, (self.d + 1) // 2}))


BOARDS = (
    Board("helm", "HELM MMLU v1.13.0", "HELM", "subjects", 57),
    Board("oll", "Open LLM Leaderboard v2", "OLL", "benchmark families", 6),
)
RULES = ("mean", "median", "borda")
COHORTS = ("common-three", "all-eligible")
CAPS = (0, 1, 2, 5, 10, 20, 40, 100)
LIMITED_CAPS = (1, 2, 5, 10, 20)
PAIRED = ("median_only", "mean_only", "both", "neither", "unresolved")
DIRECTIONS = PAIRED[:2]
MECHANISM = ("gain", "gap", "both_pass", "both_fail", "unresolved")


def _integer(value, context):
    if type(value) is not int or value < 0:
        raise ValueError(f"{context}: expected a nonnegative integer, got {value!r}")
    return value


def _expected(rows, key, expected, name):
    indexed = {}
    for row in rows:
        idx = tuple(row[col] for col in key)
        for col, value in zip(key, idx):
            if col in ("k", "cap"):
                _integer(value, (name, idx, col))
        if idx in indexed:
            raise ValueError(f"{name}: duplicate key {idx}")
        indexed[idx] = row
    missing, extra = expected - indexed.keys(), indexed.keys() - expected
    if missing or extra:
        raise ValueError(f"{name}: missing {len(missing)} {sorted(missing, key=str)[:3]}; "
                         f"off-grid {len(extra)} {sorted(extra, key=str)[:3]}")
    return indexed


def _partition(row, components, context):
    n = _integer(row["n"], (context, "n"))
    count = sum(_integer(row[k], (context, k)) for k in components)
    if count != n:
        raise ValueError(f"{context}: counts sum to {count}, not n={n}")
    return n


def _bounds(value, n, context):
    if not isinstance(value, list) or len(value) != 2:
        raise ValueError(f"{context}: expected [certified_lower, certified_upper]")
    lo, hi = (_integer(v, context) for v in value)
    if not lo <= hi <= n:
        raise ValueError(f"{context}: invalid count bounds in cohort of {n}")
    return lo, hi


@dataclass(frozen=True)
class Snapshot:
    name: str
    full: dict
    paired: dict
    unions: dict
    mechanism: dict

    @classmethod
    def load(cls, doc):
        if not isinstance(doc.get("snapshot"), str) or not re.fullmatch(r"[\w./:-]+", doc["snapshot"]):
            raise ValueError("Provide a stable results snapshot ID")
        if doc.get("schema_version") != 1:
            raise ValueError("Unsupported presentation intake schema")
        full = _expected(
            doc["full_grid"], ("board", "cohort", "rule", "cap", "k"),
            {(b.key, *rest) for b in BOARDS
             for rest in product(COHORTS, RULES, CAPS, range(b.d + 1))}, "full_grid",
        )
        paired = _expected(
            doc["paired_grid"], ("board", "cap", "k"),
            {(b.key, c, k) for b in BOARDS for c, k in product(LIMITED_CAPS, b.limited_k)}, "paired_grid",
        )
        unions = _expected(doc["unions"], ("board",), {(b.key,) for b in BOARDS}, "unions")
        mechanism = _expected(
            doc["mechanism"], ("board", "direction", "state"),
            {(b.key, dr, s) for b in BOARDS for dr, s in product(DIRECTIONS, MECHANISM)}, "mechanism",
        )
        for b in BOARDS:
            shared_n, roster_n = set(), set()
            for cohort, rule in product(COHORTS, RULES):
                n = None
                baseline = None
                lower = {}
                for i, c in enumerate(CAPS):
                    for k in range(b.d + 1):
                        key = (b.key, cohort, rule, c, k)
                        row = full[key]
                        this_n = _partition(row, ("already_first", "reach", "fail", "unresolved"), key)
                        if n is None:
                            n, baseline = this_n, row["already_first"]
                        elif n != this_n or baseline != row["already_first"]:
                            raise ValueError(f"{key}: cohort or baseline changes across budgets")
                        if row["already_first"] > (1 if cohort == "all-eligible" else 0):
                            raise ValueError(f"{key}: invalid baseline sole-winner count")
                        if (c == 0 or k == 0) and (row["reach"] or row["unresolved"]):
                            raise ValueError(f"{key}: challenger cannot become sole first with no change")
                        # Incomplete certification can be uneven, but cannot prove a smaller budget
                        # reaches more submissions than a larger budget could possibly reach.
                        lower[c, k] = max(row["reach"], lower.get((c, k - 1), 0),
                                          lower.get((CAPS[i - 1], k), 0) if i else 0)
                        if lower[c, k] > row["reach"] + row["unresolved"]:
                            raise ValueError(f"{key}: certified counts contradict budget monotonicity")
                if cohort == "common-three":
                    shared_n.add(n)
                else:
                    roster_n.add(n)
                    if n - baseline < min(shared_n):
                        raise ValueError(f"{b.key}/{rule}: common-three exceeds rule-specific challengers")
            if len(shared_n) != 1 or len(roster_n) != 1:
                raise ValueError(f"{b.key}: F1 common cohort or total roster differs across rules")
            union = unions[b.key,]
            n = _integer(union["n"], (b.key, "paired n"))
            a_mean, a_median, a_borda = [full[b.key, "all-eligible", r, 0, 0]["already_first"] for r in RULES]
            roster = min(roster_n)
            if not (roster - a_mean - a_median <= n <= roster - max(a_mean, a_median)
                    and n - a_borda <= min(shared_n) <= n):
                raise ValueError(f"{b.key}: incompatible common-three, primary-pair, and all-eligible cohorts")
            cells = [paired[b.key, c, k] for c, k in product(LIMITED_CAPS, b.limited_k)]
            for cell in cells:
                if _partition(cell, PAIRED, (b.key, cell["cap"], cell["k"])) != n:
                    raise ValueError(f"{b.key}: F2 and T1 paired cohort sizes differ")
            plus = _bounds(union["median_only"], n, (b.key, "D+"))
            minus = _bounds(union["mean_only"], n, (b.key, "D-"))
            both = _bounds(union["both_directions"], n, (b.key, "Dboth"))
            if both[0] > min(plus[1], minus[1]) or both[1] < max(0, plus[0] + minus[0] - n):
                raise ValueError(f"{b.key}: within-target overlap contradicts direction counts")
            for direction, (lo, hi) in zip(DIRECTIONS, (plus, minus)):
                definite = [x[direction] for x in cells]
                if hi < max(definite) or lo > sum(x[direction] + x["unresolved"] for x in cells):
                    raise ValueError(f"{b.key}/{direction}: target-union counts contradict F2 cells")
                total, ids = 0, []
                for state in MECHANISM:
                    mkey = (b.key, direction, state)
                    m = mechanism[mkey]
                    nc = _integer(m["cells"], (mkey, "cells"))
                    ni = _integer(m["ids"], (mkey, "ids"))
                    if not (0 <= ni <= min(nc, hi) and (ni > 0) == (nc > 0)
                            and nc <= ni * len(cells)):
                        raise ValueError(f"{mkey}: inconsistent cells and distinct IDs")
                    total += nc
                    ids.append(ni)
                if total != sum(definite) or (not any(x["unresolved"] for x in cells) and sum(ids) < lo):
                    raise ValueError(f"{b.key}/{direction}: crossed-gap support contradicts F2 or T1")
        return cls(doc["snapshot"], full, paired, unions, mechanism)


def board_decision(row):
    """The design's *descriptive* 5% rule; no test on a random sample."""
    n = row["n"]
    if not n:
        return "No cohort", None
    need = (n + 19) // 20
    limits = [row[d] for d in DIRECTIONS]
    if any(hi < need for _, hi in limits):
        return "No", need
    if all(lo >= need for lo, _ in limits):
        return "Yes", need
    return "Unresolved", need
