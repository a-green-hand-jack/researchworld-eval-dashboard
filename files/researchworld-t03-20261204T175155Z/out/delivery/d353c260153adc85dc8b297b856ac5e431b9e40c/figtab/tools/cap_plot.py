"""Shared-width panels for case-level summaries at discrete work caps.

This module lays out supplied estimates and interval endpoints; it performs no
aggregation, interval calculation, or significance test.
"""
from dataclasses import dataclass
from math import isfinite

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FixedFormatter, FixedLocator, MaxNLocator, NullLocator, PercentFormatter

from style import SERIES, WIDTH_IN, exhibit_style, save_exhibit


@dataclass(frozen=True)
class Rate:
    estimate: float
    lower: float
    upper: float

    def __post_init__(self):
        if not all(isfinite(x) and 0 <= x <= 1 for x in self):
            raise ValueError(f"rate and interval bounds must be finite fractions: {self}")
        if self.lower > self.upper:
            raise ValueError(f"reversed interval: {self}")

    def __iter__(self):
        return iter((self.estimate, self.lower, self.upper))


def _rows(data, datasets, models, methods):
    expected_panels = {(ds, model) for ds in datasets for model in models}
    expected = {(ds, model, method) for ds, model in expected_panels for method in methods}
    if set(data) != expected:
        raise ValueError(f"wrong coverage: missing {expected - set(data)}, extra {set(data) - expected}")
    for key, cells in data.items():
        if not cells or any(not isinstance(cap, int) or cap < 1 for cap in cells):
            raise ValueError(f"expected positive integer caps for {key}")
        if any(rate is not None and not isinstance(rate, Rate) for rate in cells.values()):
            raise TypeError(f"expected Rate or declared missing (None) at every cap for {key}")
    for ds in datasets:
        # Keep matched cap grids comparable across a dataset's model panels. A
        # documented unavailable point is explicit None rather than a dropped cell.
        keys = [(ds, model, method) for model in models for method in methods]
        caps = sorted(data[keys[0]])
        if any(caps != sorted(data[key]) for key in keys[1:]):
            raise ValueError(f"nonmatching work cap grids for {ds}")
        yield ds, caps


def draw_vs_cap(data, datasets, models, methods, *, ylabel, xlabel, criterion=None, zoom_to_rates=False):
    """Return a figure with one dataset per row and one fitted model per column.

    ``data[(ds, model, method)][cap]`` contains a ``Rate`` or explicit ``None``
    for unavailable estimates. Caps are positive integers in the units of the
    supplied axis label. Methods and panels remain in caller-specified order.
    Same-cap marks are slightly dodged to keep overlapping intervals readable.
    Optional zoom uses a common zero-based scale enclosing all marks and intervals.
    """
    if len(set(datasets)) != len(datasets) or not datasets:
        raise ValueError("expected a nonempty ordered set of datasets")
    if not 1 <= len(models) <= 2 or len(set(models)) != len(models):
        raise ValueError("expected one or two distinct model columns at 396 bp")
    if not 1 <= len(methods) <= len(SERIES) or len(set(methods)) != len(methods):
        raise ValueError("too many or duplicate estimator styles")
    if criterion is not None and not 0 < criterion < 1:
        raise ValueError("criterion must be a probability strictly between zero and one")
    rows = list(_rows(data, datasets, models, methods))
    if zoom_to_rates:
        upper = max((max(r.upper, r.estimate) for cfg in data.values() for r in cfg.values() if r), default=.01)
        ticks = MaxNLocator(nbins=4, steps=[1, 2, 5, 10]).tick_values(0, max(.01, upper))
        ticks = ticks[ticks <= 1.0000001]
        ymax = float(ticks[-1])
        decimals = max(0, next(k for k in range(3) if np.allclose(ticks * 100, np.round(ticks * 100, k))))
    else:
        ymax, ticks, decimals = 1., [0, .25, .50, .75, 1], 0
    with exhibit_style():
        fig, axes = plt.subplots(len(rows), len(models), squeeze=False, sharey=True,
                                 figsize=(WIDTH_IN, 1.33 * len(rows) + 0.52),
                                 layout="constrained")
        legend = []
        for (ds, caps), panels in zip(rows, axes):
            positions = np.log2(caps)
            step = float(min(np.diff(positions))) if len(positions) > 1 else 1
            for model, ax in zip(models, panels):
                ax.grid(axis="y", visible=True)
                if criterion is not None:
                    ax.axhline(criterion, color="#555555", linestyle=":", linewidth=1.0, zorder=1)
                ax.set_title(f"{ds} · {model}")
                ax.set_ylim(-0.035 * ymax, 1.055 * ymax)
                ax.yaxis.set_major_locator(FixedLocator(ticks))
                ax.yaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=decimals, symbol=""))
                ax.set_xlim(positions[0] - 0.28 * step, positions[-1] + 0.28 * step)
                ax.xaxis.set_major_locator(FixedLocator(positions))
                ax.xaxis.set_minor_locator(NullLocator())
                ax.xaxis.set_major_formatter(FixedFormatter([f"{b:,}" for b in caps]))
                for i, (method, styling) in enumerate(zip(methods, SERIES)):
                    x = positions + (i - (len(methods) - 1) / 2) * 0.09 * step
                    cells = [data[(ds, model, method)][b] for b in caps]
                    y = [np.nan if cell is None else cell.estimate for cell in cells]
                    line, = ax.plot(x, y, **styling, label=method, zorder=3,
                                    markersize=3.4, markerfacecolor='none', markeredgewidth=.85)
                    exists = [k for k, cell in enumerate(cells) if cell is not None]
                    lo = [cells[k].lower for k in exists]
                    hi = [cells[k].upper for k in exists]
                    ax.vlines(x[exists], lo, hi, color=styling["color"], linewidth=0.85, zorder=2)
                    if len(legend) < len(methods):
                        legend.append(line)
        fig.supylabel(ylabel, fontsize=8.5)
        fig.supxlabel(xlabel, fontsize=8.5)
        fig.legend(handles=legend, loc="outside upper center", ncols=len(methods))
    return fig


def save_vs_cap(path, data, datasets, models, methods, *, title, **kwargs):
    with exhibit_style():
        fig = draw_vs_cap(data, datasets, models, methods, **kwargs)
        try:
            save_exhibit(fig, path, title)
        finally:
            plt.close(fig)
