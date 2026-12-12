"""Calibration-scarcity display. No ranks, intervals, or fit laws estimated here."""

from dataclasses import dataclass

import matplotlib as mpl
from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import FixedLocator, PercentFormatter, StrMethodFormatter
import numpy as np

from .common import FIGURE_FONT_BP, FULL_WIDTH_BP, METHODS, Interval, axes_style, save_vector


N_CAL = (100, 225, 800)
RANK_METHODS = ("strict", "quota", "count_aware")


@dataclass(frozen=True)
class FitRange:
    """Quantile endpoints of a distribution across fits, not confidence bounds."""
    low: float
    median: float
    high: float

    def check(self):
        if not 0 <= self.low <= self.median <= self.high <= 1:
            raise ValueError(f"invalid realized-fit quantiles: {self!r}")


@dataclass(frozen=True)
class RankRow:
    # Same n_cal order as N_CAL. Strict is deterministic fixed 90% quota;
    # count aware has no planned quota (do NOT classify as induced fallback).
    strict_full: tuple[Interval, ...]
    quota_full: tuple[Interval, ...]
    quota_planned: tuple[float, ...]
    quota_induced: tuple[float, ...]
    lattice_full: tuple[Interval, ...]
    # Analysis-owned absolute summaries, not paired gaps. Keep total and
    # rare-face burden and paired total-burden contrasts in the rank ledger.
    quota_slack: tuple[Interval, ...]
    lattice_slack: tuple[Interval, ...]
    # Realized Rρ(c) by rank method at the adjudicated count cell, at common
    # quantile levels, separately for held-out estimation and conditional Beta.
    held_out: dict[str, FitRange | None]
    beta: dict[str, FitRange | None]
    eligible: dict[str, int]


def _level(iv, *, gap=False):
    minimum = -1 if gap else 0
    if (None in (iv.estimate, iv.lower, iv.upper) or not minimum <= iv.estimate <= 1
            or not iv.lower <= iv.estimate <= iv.upper):
        raise ValueError(f"missing or invalid rank summary {iv!r}")


def _error(ax, x, records, *, color, marker, linestyle="none", multiply=1):
    y = np.asarray([v.estimate for v in records])
    lo = y - np.asarray([v.lower for v in records])
    hi = np.asarray([v.upper for v in records]) - y
    ax.errorbar(x, y * multiply, yerr=multiply * np.stack((lo, hi)), color=color,
                marker=marker, linestyle=linestyle, markersize=3.9,
                linewidth=0.8, capsize=1.8, capthick=0.65, zorder=3)


def _row(axes, row):
    for records in (row.strict_full, row.quota_full, row.quota_planned, row.quota_induced,
                    row.lattice_full, row.quota_slack, row.lattice_slack):
        if len(records) != len(N_CAL):
            raise ValueError("rank display requires all three calibration sizes")
    for records in (row.strict_full, row.quota_full, row.lattice_full):
        for iv in records:
            _level(iv)
    for records in (row.quota_slack, row.lattice_slack):
        for iv in records:
            _level(iv, gap=True)
    for total, a, b in zip(row.quota_full, row.quota_planned, row.quota_induced):
        if not (0 <= a <= 1 and 0 <= b <= 1 and np.isclose(a + b, total.estimate, rtol=0, atol=1e-8)):
            raise ValueError("quota full rate must partition into planned and count-induced rates")

    full_ax, gap_ax, fit_ax = axes
    x = np.arange(len(N_CAL))
    full_ax.bar(x, row.quota_planned, width=0.31, color="#76adc6", edgecolor="#00699b", linewidth=0.6)
    full_ax.bar(x, row.quota_induced, bottom=row.quota_planned, width=0.31,
                color="white", edgecolor="#00699b", hatch="///", linewidth=0.6)
    for offset, name, vals in ((-.24, "strict", row.strict_full),
                               (0, "quota", row.quota_full),
                               (.24, "count_aware", row.lattice_full)):
        s = METHODS[name]
        _error(full_ax, x + offset, vals, color=s.color, marker=s.marker, linestyle="none")
    full_ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    for dx, method, vals in ((-.08, "quota", row.quota_slack),
                             (.08, "count_aware", row.lattice_slack)):
        s = METHODS[method]
        _error(gap_ax, x + dx, vals, color=s.color, marker=s.marker, multiply=100)
    gap_ax.axhline(0, color="#3f3f3f", linestyle=(0, (2, 2)), linewidth=0.7)
    gap_ax.yaxis.set_major_formatter(StrMethodFormatter("{x:g}"))
    for ax in (full_ax, gap_ax):
        ax.set_xticks(x, list(map(str, N_CAL)))
        ax.set_xlim(-.45, 2.45)
        ax.grid(False, axis="x")
    if any(set(v) != set(RANK_METHODS) for v in (row.held_out, row.beta, row.eligible)):
        raise ValueError("fit diagnostics require matched eligibility for the three rank policies")
    labels = []
    for i, (method, name) in enumerate(zip(RANK_METHODS, ("Strict", "Quota", "Count-aware"), strict=True)):
        eligible = row.eligible[method]
        labels.append(f"{name}\n{eligible:,}")
        for dx, values, marker, color in ((-.11, row.held_out, "o", "#333333"),
                                           (.11, row.beta, "x", "#9c326c")):
            q = values[method]
            if (q is None) != (eligible < 2):
                raise ValueError(f"{method}: availability of quantiles disagrees with eligible count")
            if q is not None:
                q.check()
                fit_ax.plot([i + dx] * 2, [q.low, q.high], color=color, linewidth=0.9)
                fit_ax.plot(i + dx, q.median, marker, color=color, markersize=3.8)
    fit_ax.set_xticks(x, labels)
    fit_ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    fit_ax.axhline(.90, color="#3f3f3f", linestyle=(0, (2, 2)), linewidth=0.7)
    fit_ax.grid(False, axis="x")


def render_mechanism(diffuse, concentrated, path, *, fit_n=225, width_bp=FULL_WIDTH_BP):
    """Two rows (diffuse and concentrated), at nominal .90 and radius .30.

    Left: fraction of outer repeats whose rare slice is full, with the quota
    fraction decomposed; count-aware intentionally can select a full rank.
    Center: absolute mean rounded-rank robust slack, in pp (pointwise CIs).
    Right: held-out and Beta-plus-test-noise median and declared quantiles
    (NOT confidence intervals) on the same eligible fits, with eligible counts
    under the method labels, at the same calibration count.
    """
    if fit_n not in N_CAL:
        raise ValueError("realized-fit diagnostic count must match an executed size")
    with mpl.rc_context(axes_style(FIGURE_FONT_BP)):
        fig, axes = plt.subplots(2, 3, figsize=(width_bp / 72, 3.36),
                                 layout="constrained", sharey="col")
        try:
            for i, (row, group) in enumerate(zip((diffuse, concentrated), axes)):
                _row(group, row)
                group[0].set_ylabel(("Diffuse", "Concentrated")[i] + "\nFull rare face")
                group[1].set_ylabel("Slack (pp)")
                group[2].set_ylabel("Fit coverage")
            lo, hi = axes[0, 0].get_ylim()
            axes[0, 0].set_ylim(min(-0.06, lo), max(1.06, hi))
            axes[0, 0].yaxis.set_major_locator(FixedLocator((0, .5, 1)))
            for ax in axes[-1, :2]:
                ax.set_xlabel("Calibration cases")
            axes[-1, 2].set_xlabel(f"{fit_n} calibration cases\nNumber of eligible fits")
            handles = [Line2D([], [], color=METHODS[m].color, marker=METHODS[m].marker,
                              linestyle="none", markersize=4, label=label)
                       for m, label in (("strict", "Strict full"), ("quota", "Quota full"),
                                        ("count_aware", "Count-aware full"))]
            handles += [Patch(facecolor="#76adc6", edgecolor="#00699b", label="Quota planned full"),
                        Patch(facecolor="white", edgecolor="#00699b", hatch="///", label="Quota fallback"),
                        Line2D([], [], color=METHODS["quota"].color, marker=METHODS["quota"].marker,
                               linestyle="none", markersize=4, label="Quota slack"),
                        Line2D([], [], color=METHODS["count_aware"].color, marker=METHODS["count_aware"].marker,
                               linestyle="none", markersize=4, label="Count-aware slack"),
                        Line2D([], [], color="#333333", marker="o", linewidth=0.9, markersize=4,
                               label="Held-out quantiles"),
                        Line2D([], [], color="#9c326c", marker="x", linewidth=0.9, markersize=4,
                               label="Beta + test noise")]
            fig.legend(handles=handles, loc="outside lower center", ncols=3, frameon=False,
                       columnspacing=1.0, handlelength=1.35, handletextpad=.45)
            save_vector(fig, path)
        finally:
            plt.close(fig)
