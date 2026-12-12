"""Summarize intervals already computed and verified by the analysis owner."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

from .read_results import DOMAINS, Directions, _records


@dataclass(frozen=True)
class IntervalWidth:
    # Measured as number of inclusive lattice ticks, not rounded endpoints.
    mean: int
    median: int


@dataclass(frozen=True)
class Pivotal:
    tasks_needed: int
    ceiling_blocked: bool
    onset_ticks: int | None
    unclipped_sufficient: bool


def _durations(steps: list[dict], limit: int) -> tuple[IntervalWidth, IntervalWidth]:
    """Longest runs with equal strict direction, allowing adjacent K values to change.

    The first item records extended comparisons; the second requires both
    budgets to be finite. For the latter, a one-sided interval breaks a run.
    """
    maxima = [[0, 0], [0, 0]]
    running = [[0, 0], [0, 0]]
    for step in steps:
        lo, hi = step["lo"], min(limit, step["hi"])
        if lo > hi:
            break
        a, b = step["k_mean"], step["k_median"]
        if a is None:
            relation = 1 if b is not None else None
        elif b is None or a < b:
            relation = 0
        elif a > b:
            relation = 1
        else:
            relation = None
        for mode, accum in enumerate(running):
            for i in range(2):
                if relation == i and (mode == 0 or (a is not None and b is not None)):
                    accum[i] += hi - lo + 1
                    maxima[mode][i] = max(maxima[mode][i], accum[i])
                else:
                    accum[i] = 0
    return tuple(IntervalWidth(*counts) for counts in maxima)


def summarize(
    path: Path, *, flags: Mapping[str, Mapping[str, Directions]], task_count: int, ticks_per_point: int,
) -> tuple[dict[str, dict[str, IntervalWidth]], dict[str, Pivotal]]:
    """Width by reversal type for the exact cap domain of each matched target.

    Read audit-owned `steps`; don't solve or guess a sub-tick crossing.
    Check coverage, bounds and consistency against the directional flags.
    """
    out: dict[str, dict[str, IntervalWidth]] = {d: {} for d in DOMAINS}
    pivotal: dict[str, Pivotal] = {}
    end = 100 * ticks_per_point
    for line_no, row in _records(path):
        try:
            id_ = row["id"]
            steps: list[dict] = row["steps"]
            next_tick = 0
            for step in steps:
                lo, hi = step["lo"], step["hi"]
                if type(lo) is not int or type(hi) is not int or lo != next_tick or not lo <= hi <= end:
                    raise ValueError("ordering steps have a gap, overlap, or invalid endpoints")
                for key in ("k_mean", "k_median"):
                    k = step[key]
                    if k is not None and (type(k) is not int or not 0 <= k <= task_count):
                        raise ValueError(f"invalid inverse budget for {key}: {k!r}")
                next_tick = hi + 1
            if next_tick != end + 1:
                raise ValueError("ordering steps do not span the entire cap lattice")
            for domain, maximum in zip(DOMAINS, (20, 100)):
                broad, finite = _durations(steps, maximum * ticks_per_point)
                d = flags[domain][id_]
                if (bool(broad.mean), bool(broad.median), bool(finite.mean), bool(finite.median)) != (
                    d.mean_better, d.median_better, d.mean_finite_better, d.median_finite_better
                ):
                    raise ValueError("ordering steps disagree with the supplied domain flags")
                if broad.mean and broad.median:
                    out[domain][id_] = finite if finite.mean and finite.median else broad
            v = row["odd_median_pivotal"]
            if task_count % 2:
                s = v["s"]
                if not 1 <= s <= (task_count + 1) // 2:
                    raise ValueError("odd-median deficit outside the matched nonwinner range")
                onset = row["median"][s]
                blocked = v["rival_median_ticks"] == end
                expect = None if blocked else v["pivotal_shortfall_ticks"] + 1
                if onset != expect or len(row["median"]) != task_count + 1:
                    raise ValueError("pivotal cap does not match the verified inverse threshold")
                pivotal[id_] = Pivotal(s, blocked, onset, v["sufficient_unclipped_inequality"])
            elif v is not None:
                raise ValueError("pivotal single-threshold fields should not apply to even median")
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"{path}:{line_no}: {exc}") from exc
    return out, pivotal


def pt_range(ticks: Sequence[int], ticks_per_point: int) -> str:
    """Render a compact span in points, retaining tiny nonzero widths."""
    if not ticks:
        return "--"
    low, high = min(ticks), max(ticks)

    def display(tick: int) -> str:
        point = tick / ticks_per_point
        if 0 < point < 0.005:
            mantissa, exponent = f"{point:.2e}".split("e")
            return f"${mantissa}\\times10^{{{int(exponent)}}}$"
        return f"{point:.2f}"

    return display(low) if low == high else f"{display(low)}--{display(high)}"
