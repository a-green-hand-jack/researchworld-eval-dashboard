"""Render reference comparisons for fitted rules without recomputing inference."""

from __future__ import annotations

from collections import Counter
from math import floor
from pathlib import Path
from typing import Mapping, Sequence

from display_style import COLUMN_IN, FULL_WIDTH_IN, SCORES, display_context, save_vector
from display_values import Estimate
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator, PercentFormatter


NOMINAL = 0.90
CAL_DEPTHS = (20, 100, 400)


def render_target_pairs(references: Sequence[tuple[float, float]], path: Path) -> None:
    """TV stress panel: pair each fit's exact latent and same-depth proxy references.

    Input is one (latent, proxy) pair per independently calibrated rule, all at
    the one calibration depth represented in the panel. Aggregate exactly equal
    pairs for drawing only. The paper reports frequencies and their uncertainty.
    """
    if not references or any(not (0 <= a <= 1 and 0 <= b <= 1) for a, b in references):
        raise ValueError("expected one valid latent/proxy pair per fit")
    groups = Counter(references)
    lower = max(-0.01, min(0.80, min(min(pair) for pair in groups) - 0.025))
    upper = 1.015
    with display_context():
        fig, ax = plt.subplots(figsize=(COLUMN_IN, 2.19), layout="constrained")
        ax.fill_between([lower, NOMINAL], NOMINAL, upper, color="#E2F1E8", zorder=0)
        ax.plot([lower, upper], [lower, upper], color="#777777", linewidth=0.8, zorder=1)
        for rule in (ax.axhline, ax.axvline):
            rule(NOMINAL, color="#777777", linestyle="--", linewidth=0.8, zorder=1)
        pairs = sorted(groups, key=groups.__getitem__, reverse=True)
        ax.scatter(
            *zip(*pairs),
            s=[18 + 96 * groups[p] / len(references) for p in pairs],
            facecolor="#005A8C", edgecolor="white", linewidth=0.55, zorder=2,
        )
        # Label discrete states when the labels cannot collide with nearby peers.
        for x, y in pairs:
            if any((u, v) != (x, y) and abs(u-x)<0.055 and abs(v-y)<0.023 for u,v in pairs):
                continue
            left = x >= 0.96
            ax.annotate(str(groups[x, y]), (x, y), xytext=(-7 if left else 7, 0),
                        textcoords="offset points", ha="right" if left else "left", va="center")
        ax.set(
            xlim=(lower, upper), ylim=(lower, upper), aspect="equal", adjustable="box",
            xlabel="Latent coverage (%)", ylabel="Same-depth proxy (%)",
        )
        for axis in (ax.xaxis, ax.yaxis):
            axis.set_major_locator(MaxNLocator(nbins=5, steps=[1, 2, 2.5, 5, 10]))
            axis.set_major_formatter(PercentFormatter(xmax=1, decimals=0, symbol=""))
        save_vector(fig, path)
        plt.close(fig)


def render_coverage_width(
    reference: Mapping[tuple[int, str], tuple[Estimate, Estimate]], path: Path,
) -> None:
    """Show fitted K=4 estimates, with each (depth, score) mapping to (width, coverage)."""
    rows = [reference[(depth, score)] for depth in CAL_DEPTHS for score in SCORES]
    for width, coverage in rows:
        width.validate()
        coverage.validate()
    c_min = min(NOMINAL, *(min(c.value, c.lower) for _, c in rows))
    w_min = min(min(w.value, w.lower) for w, _ in rows)
    w_max = max(max(w.value, w.upper) for w, _ in rows)
    xlim = (max(-0.015, floor((w_min-0.025)*10)/10), w_max + 0.04)
    with display_context():
        fig, axs = plt.subplots(1, 3, sharex=True, sharey=True, figsize=(FULL_WIDTH_IN, 2.45))
        fig.subplots_adjust(left=0.106, right=0.965, bottom=0.22, top=0.775, wspace=0.14)
        for depth, ax in zip(CAL_DEPTHS, axs, strict=True):
            ax.set_title(f"{depth} labels/item")
            ax.axhline(NOMINAL, color="#777777", linestyle="--", linewidth=0.8, zorder=1)
            for score, (_, color, marker) in SCORES.items():
                width, coverage = reference[(depth, score)]
                ax.hlines(coverage.value, width.lower, width.upper, color=color)
                ax.vlines(width.value, coverage.lower, coverage.upper, color=color)
                ax.plot(
                    width.value, coverage.value, marker=marker, color=color,
                    markerfacecolor="none", linestyle="none", markersize=5.4,
                )
            ax.set_xlim(*xlim)
            ax.set_ylim(max(-0.025, c_min-0.04), 1.025)
            for axis in (ax.xaxis, ax.yaxis):
                axis.set_major_locator(MaxNLocator(nbins=4, steps=[1, 2, 2.5, 5, 10]))
                axis.set_major_formatter(PercentFormatter(xmax=1, decimals=0, symbol=""))
            ax.grid(axis="y")
        keys = [Line2D([], [], color=color, marker=marker, markerfacecolor="white", label=label,
                       linestyle="none", markersize=5.4) for label, color, marker in SCORES.values()]
        fig.legend(handles=keys, loc="upper center", ncol=len(keys), columnspacing=1.2)
        fig.supxlabel("Mean feasible coordinate projection width (%)", y=0.034, fontsize=9)
        fig.supylabel("Latent coverage (%)", x=0.017, fontsize=9)
        save_vector(fig, path)
        plt.close(fig)
