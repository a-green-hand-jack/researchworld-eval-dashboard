"""Plot empirical budget curves; metric reduction and intervals are done upstream.

Each supplied curve is a data frame of k, estimate, lo, hi. Estimates and
intervals must already be in the axis units. Missing estimates break the line.
"""

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd
from matplotlib.ticker import MaxNLocator, PercentFormatter

from style import METHODS, RC, WIDTH_IN, method_legend, save_figure

AUDIT_ORDER = ["group_tail", "pooled", "uniform"]
REPLAY_ORDER = ["group_tail", "pooled", "coverage"]
AXIS_K = "Measured benchmarks, k"
REFERENCE_COLOR = "#686868"


def values(data: pd.DataFrame) -> np.ndarray:
    if data.empty:
        raise ValueError("empty curve")
    a = data.sort_values("k")[["k", "estimate", "lo", "hi"]].to_numpy(dtype=float).T
    k, y, lo, hi = a
    if not np.all(np.isfinite(k) & (k >= 0) & (k == np.floor(k))) or len(k) != len(set(k)):
        raise ValueError("budgets must be distinct, nonnegative integers")
    if (np.isinf(a).any() or not np.array_equal(np.isnan(lo), np.isnan(hi))
            or (np.isfinite(lo) & np.isnan(y)).any() or (lo > hi).any()):
        raise ValueError("inconsistent estimates or intervals")
    return a


def check_common_grid(curves: dict[str, pd.DataFrame], order: list[str]) -> np.ndarray:
    arrays = [values(curves[m]) for m in order]
    grid = arrays[0][0]
    if not all(np.array_equal(a[0], grid) for a in arrays):
        raise ValueError("methods do not share the requested budget grid")
    if grid[0] == 0 and not all(np.array_equal(a[1:, 0], arrays[0][1:, 0], equal_nan=True) for a in arrays):
        raise ValueError("methods at k=0 must use the same marginal-mean prior")
    return grid


def axes_style(ax, grid, ticks=None):
    # Mark only the actual measured budgets; use a subset of labels on long grids.
    grid = np.asarray(grid)
    if ticks is not None:
        if not set(ticks) <= set(grid):
            raise ValueError("labeled budgets must be on the grid")
    elif len(grid) <= 7:
        ticks = grid
    else:
        scale = np.ptp(grid)
        chosen = [grid[0]]
        for k in grid[1:-1]:
            if k - chosen[-1] >= scale / 7 and grid[-1] - k >= scale / 7:
                chosen.append(k)
        ticks = [*chosen, grid[-1]]
    ax.set_xticks(ticks)
    padding = max(0.28, 0.025 * (grid[-1] - grid[0]))
    ax.set_xlim(grid[0] - padding, grid[-1] + padding)
    ax.yaxis.set_major_locator(MaxNLocator(4))
    ax.ticklabel_format(axis="y", style="plain", useOffset=False)


def lines(ax, curves, order, *, with_bands, ticks=None):
    grid = check_common_grid(curves, order)
    for method in reversed(order):  # visually keep the two experimental selectors in front
        k, y, lo, hi = values(curves[method])
        settings = METHODS[method]
        if with_bands:
            ax.fill_between(k, lo, hi, color=settings["color"], edgecolor="none", alpha=.115, zorder=1)
        ax.plot(k, y, **settings, markevery=list(np.flatnonzero(k > 0)), zorder=3)
    if grid[0] == 0:
        prior_y = values(curves[order[0]])[1, 0]
        ax.plot([0], [prior_y], color=REFERENCE_COLOR, marker="o", zorder=4)
    axes_style(ax, grid, ticks)
    return grid


def layout(n):
    fig, axes = plt.subplots(1, n, figsize=(WIDTH_IN, 2.8))
    fig.set_layout_engine("constrained", rect=(0, .073, 1, .824), w_pad=.045, wspace=.04)
    fig.supxlabel(AXIS_K, y=.014, fontsize=8.5)
    return fig, axes


def matched_plot(path: Path, modelwise, grouped, group_delta, *, contrast_budget: int):
    """MTEB common-target absolute RMSE and paired grouped Δ RMSE."""
    with plt.rc_context(RC):
        fig, (ax1, ax2, ax3) = layout(3)
        try:
            ax2.sharey(ax1)
            grid = lines(ax1, modelwise, AUDIT_ORDER, with_bands=False)
            if not np.array_equal(lines(ax2, grouped, AUDIT_ORDER, with_bands=False), grid):
                raise ValueError("MTEB split regimes do not share budgets")
            ax1.set(title="Model-wise", ylabel="RMSE (score points)")
            ax2.set_title("Publisher-disjoint")
            ax2.tick_params(axis="y", labelleft=False)
            k, y, lo, hi = values(group_delta)
            if not np.array_equal(k, grid[grid > 0]):
                raise ValueError("paired contrast must include the positive budgets of the main curve")
            focus = k == contrast_budget
            if focus.sum() != 1 or not np.isfinite(np.stack([y, lo, hi])[:, focus]).all():
                raise ValueError("prespecified paired contrast is missing")
            ax3.axhline(0, color=REFERENCE_COLOR, linewidth=.8, linestyle="--", zorder=2)
            ax3.axvline(contrast_budget, color="#d2e4ed", linewidth=4.4, zorder=1)
            style = METHODS["group_tail"]
            ax3.vlines(k, lo, hi, color=style["color"], linewidth=1.0, zorder=3)
            ax3.scatter(k, y, s=np.where(focus, 23, 12), color=style["color"], zorder=4)
            axes_style(ax3, grid)
            ax3.set(title="GroupTail − Pooled", ylabel="Δ RMSE (score points)")
            fig.legend(handles=method_legend(AUDIT_ORDER), loc="upper center", ncol=3, bbox_to_anchor=(.5, .997))
            save_figure(fig, path)
        finally:
            plt.close(fig)


def replay_plot(path: Path, mae, exact, bound, *, mae_limit: float, exact_minimum_pct: float):
    """MTEB all-unrun exact-k errors and percentage with all panel scores recorded."""
    for method in REPLAY_ORDER:
        if np.any(values(mae[method])[1:] < 0):
            raise ValueError("MAE values must be nonnegative score points")
        p = values(exact[method])[1:]
        if np.any((p < -1e-6) | (p > 100 + 1e-6)):
            raise ValueError("exact-input coverage must be in [0, 100] percent")
    with plt.rc_context(RC):
        fig, (ax1, ax2) = layout(2)
        try:
            ticks = [0, 4, 8, 16, 24, 32]
            grid = lines(ax1, mae, REPLAY_ORDER, with_bands=True, ticks=ticks)
            if not np.array_equal(lines(ax2, exact, REPLAY_ORDER, with_bands=True, ticks=ticks), grid):
                raise ValueError("MAE and coverage estimates do not share budgets")
            k = bound.k.to_numpy()
            upper = (100 * bound.upper_fraction).to_numpy()
            if not np.array_equal(k, np.arange(1, int(grid[-1]) + 1)) or not np.all((0 <= upper) & (upper <= 100)):
                raise ValueError("mask upper bound must span all positive budgets within the figure")
            for data in exact.values():
                positive = data.loc[data.k.gt(0)]
                if np.any(positive.estimate.to_numpy() > upper[positive.k.to_numpy(dtype=int) - 1] + 1e-8):
                    raise ValueError("observed coverage exceeds the exact-input upper bound")
            bound_style = dict(color="#191919", linestyle=(0, (7, 3)), linewidth=1.1, label="Mask upper bound")
            ax2.plot(k, upper, **bound_style, zorder=2)
            ax1.set(title="Error when evaluable", ylabel="MAE (score points)")
            ax2.set(title="Replay availability", ylabel="Suite models with all inputs")
            ax2.yaxis.set_major_formatter(PercentFormatter(xmax=100, decimals=0))
            ax2.set_yticks([0, 25, 50, 75, 100])
            ax2.set_ylim(-3, 103)
            for ax, level in [(ax1, mae_limit), (ax2, exact_minimum_pct)]:
                ax.axhline(level, color=REFERENCE_COLOR, linewidth=.8, linestyle=":", zorder=2)
            handles = [*method_legend(REPLAY_ORDER), Line2D([], [], **bound_style)]
            fig.legend(handles=handles, loc="upper center", ncol=4, bbox_to_anchor=(.5, .997))
            save_figure(fig, path)
        finally:
            plt.close(fig)
