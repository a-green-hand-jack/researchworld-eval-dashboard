"""Render supplied points and intervals without estimating or re-basing them."""

from __future__ import annotations

from math import ceil, isfinite

from matplotlib.ticker import FuncFormatter

CASE_RESAMPLE = "whole_case_paired_resample"
EXACT_PAIR = "dedicated_pair_exact"
EXACT_REPLICATE = "designated_replicate_exact"
CONSERVATIVE = "designated_replicate_conservative_difference"


def check_estimate(summary, *, difference=False):
    """A measured point may lack an interval; an undefined point must lack both."""
    if summary["status"] in {"undefined", "unavailable", "insufficient"}:
        if not summary["reason"].strip() or any(k in summary for k in ("estimate", "lo", "hi", "basis")):
            raise ValueError("A missing estimate needs a reason, not an imputed coordinate")
        return
    if summary["status"] != "measured" or summary["basis"] not in {
        CASE_RESAMPLE, EXACT_PAIR, EXACT_REPLICATE, CONSERVATIVE,
    }:
        raise ValueError("Unknown statistic status or inference basis")
    floor = -1 if difference else 0
    point = summary["estimate"]
    if not isfinite(point) or not floor <= point <= 1:
        raise ValueError(f"Invalid estimate: {point}")
    lo, hi = summary["lo"], summary["hi"]
    if lo is None and hi is None:
        if not summary["interval_reason"].strip():
            raise ValueError("Point-only estimate requires a reason")
        return
    if lo is None or hi is None or not (isfinite(lo) and isfinite(hi) and floor <= lo < hi <= 1):
        raise ValueError("Invalid or degenerate interval")
    if summary["basis"] in {EXACT_PAIR, EXACT_REPLICATE, CONSERVATIVE} and not lo - 1e-10 <= point <= hi + 1e-10:
        raise ValueError("Exact/conservative limits use a different estimate or denominator")


def h_point(ax, y, summary, *, color="#222222", marker="o", x_na=None, hollow=False):
    """Add a horizontal interval and point; no point is implied by an n/a label."""
    if summary["status"] != "measured":
        if x_na is not None:
            ax.text(x_na, y, "n/a", color="#666666", ha="center", va="center")
        return
    if summary["lo"] is not None:
        ax.hlines(y, summary["lo"], summary["hi"], color=color, linewidth=1.15, zorder=3, clip_on=False)
        ax.plot([summary["lo"], summary["hi"]], [y, y], "|", color=color,
                markersize=4.8, zorder=3, clip_on=False)
    ax.plot(summary["estimate"], y, marker=marker, markersize=4.8, color=color,
            markerfacecolor="white" if hollow else color, markeredgewidth=0.85,
            zorder=4, clip_on=False)


def difference_span(summaries, *, min_half_range=0.10, step=0.05):
    """Use one symmetric scale for signed differences, without clipping any data."""
    values = [min_half_range]
    for summary in summaries:
        if summary["status"] == "measured":
            values.extend(abs(summary[k]) for k in ("estimate", "lo", "hi") if summary[k] is not None)
    # Avoid a jump when an exported endpoint is a float just above a grid step.
    return min(1.0, step * ceil((max(values) - 1e-9) / step))


PP_FORMAT = FuncFormatter(lambda x, _: f"{100*x:+.0f}" if abs(x) > 1e-9 else "0")
