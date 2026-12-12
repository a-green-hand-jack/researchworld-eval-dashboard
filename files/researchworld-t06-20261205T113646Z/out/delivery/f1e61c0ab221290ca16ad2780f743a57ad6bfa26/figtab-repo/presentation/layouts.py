"""Main-display layouts for the NeurIPS single-column placement width.

These functions accept vetted render inputs from a run-specific adapter. Do
not construct fake case records to generate production assets. A missing panel
or inapplicable family requires a documented layout/caption decision.
"""

from dataclasses import dataclass
import math
from pathlib import Path
from typing import Mapping, Sequence

import matplotlib as mpl
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator, PercentFormatter

from .decisions import Counts
from .vector import BLUE, GRAY, ORANGE, budget_axis, decision_layers, paired_layers, save_pdf, style

FULL_WIDTH_BP = 396  # 5.5 in at 72 PDF/PostScript big points per inch
PLOT_TYPE_BP = 9


@dataclass(frozen=True)
class RandomMean:
    """Per-draw mean loss and analysis-owned MC bounds (fraction, not percent).

    `mean=None` allows a checked enclosing band when some signs cannot be
    imputed. It never asks the renderer to invent a midpoint estimate.
    """

    draws: int
    lo: float
    hi: float
    mean: float | None

    def __post_init__(self) -> None:
        if type(self.draws) is not int or self.draws < 1:
            raise ValueError('positive integer draw count required')
        if not 0 <= self.lo <= self.hi <= 1:
            raise ValueError('expected ordered interval endpoints in [0,1]')
        if self.mean is not None and not self.lo <= self.mean <= self.hi:
            raise ValueError('reported mean lies outside its plotted interval')


@dataclass(frozen=True)
class MTFamily:
    """Paired results already reduced to the same strict contrast IDs."""

    title: str
    human: Mapping[int, Counts]
    gpt: Mapping[int, Counts]


def _figure(height_in: float) -> Figure:
    fig = Figure(figsize=(FULL_WIDTH_BP / 72, height_in), layout='constrained')
    FigureCanvasAgg(fig)
    return fig


def _fraction_ylim(maximum: float) -> tuple[float, float]:
    # Include zero and leave a little room for endpoint marks near the top.
    upper = min(1.04, max(0.002, maximum * 1.14))
    return -0.045 * upper, upper


def arena_figure(destination: Path, *, n_rows: int, ticks: Sequence[int],
                 adjacent: Mapping[int, Counts], challengers: Mapping[int, Counts],
                 random_mean: Mapping[int, RandomMean] | None = None,
                 all_random_mean: Mapping[int, RandomMean] | None = None,
                 random_ticks: Sequence[int] = (), percent_ticks: Sequence[int] | None = None) -> None:
    """Two target strata and, if supplied, a separate global exactly-k panel."""
    ks = sorted(adjacent)
    if ks != sorted(challengers):
        raise ValueError('Arena strata require the same displayed valuation budgets')
    if random_mean is not None and not random_ticks:
        raise ValueError('the random panel needs its own evaluated tick budgets')
    if all_random_mean is not None and (random_mean is None or all_random_mean.keys() != random_mean.keys()):
        raise ValueError('random series must have the same evaluated budgets')
    with mpl.rc_context(style(PLOT_TYPE_BP)):
        fig = _figure(3.45 if random_mean is not None else 2.08)
        grid = fig.add_gridspec(2 if random_mean is not None else 1, 2)
        ax_a = fig.add_subplot(grid[0, 0])
        ax_b = fig.add_subplot(grid[0, 1], sharey=ax_a)
        for ax, tag, family, data in ((ax_a, 'a', 'Adjacent orders', adjacent),
                                      (ax_b, 'b', 'Leader–challenger', challengers)):
            n = decision_layers(ax, data)
            ax.set_title(f'({tag}) {family}, n={n}', loc='left')
            budget_axis(ax, shown=ks, ticks=ticks, n_rows=n_rows,
                        top=True, label=False, percent_ticks=percent_ticks)
        ax_a.set_ylabel('Share of contrasts')
        ax_b.tick_params(labelleft=False)
        fig.suptitle('At most k edits · top ticks in % of scheduled judgments')
        if random_mean is not None:
            ax = fig.add_subplot(grid[1, :])
            _global_random_layer(ax, random_mean, all_random_mean)
            budget_axis(ax, shown=sorted(random_mean), ticks=random_ticks, n_rows=n_rows,
                        top=False)
            ax.set_ylabel('Mean share lost')
        else:
            for ax in (ax_a, ax_b):
                ax.set_xlabel('Reversed judgments, k')
        handles, labels = ax_a.get_legend_handles_labels()
        order = [2, 0, 1]  # witnessed, unresolved, not ruled out
        fig.legend([handles[i] for i in order], [labels[i] for i in order],
                   loc='outside lower center', ncols=3, frameon=False, handlelength=1.5)
        save_pdf(fig, destination, width_bp=FULL_WIDTH_BP)


def _global_random_layer(ax, primary: Mapping[int, RandomMean],
                         secondary: Mapping[int, RandomMean] | None) -> None:
    ks = sorted(primary)
    x = [math.log2(1 + k) for k in ks]
    upper, ns = 0, set()
    layers = [(primary, ORANGE, 'D', 'Target union')]
    if secondary is not None:
        layers.append((secondary, GRAY, '^', 'All strict pairs'))
    for series, color, marker, label in layers:
        lows, highs = [series[k].lo for k in ks], [series[k].hi for k in ks]
        upper = max(upper, *highs)
        ns |= {point.draws for point in series.values()}
        ax.vlines(x, lows, highs, colors=color, linewidth=1.15)
        for ys in (lows, highs):
            ax.plot(x, ys, marker='_', linestyle='none', ms=5, color=color)
        ax.plot(x, [series[k].mean for k in ks], marker=marker, linestyle='none',
                ms=3.5, color=color, label=label)
    draws = f'{min(ns):,}' if len(ns) == 1 else f'{min(ns):,}–{max(ns):,}'
    ax.set_title(f'(c) Random exactly-k edits · {draws} draws per budget', loc='left')
    ax.legend(loc='upper left', frameon=False, ncols=1, handlelength=1, borderaxespad=0.12)
    ax.set_ylim(*_fraction_ylim(upper))
    ax.yaxis.set_major_locator(MaxNLocator(4, prune='lower'))
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.axhline(0, color=GRAY, linewidth=0.65)


def mt_figure(destination: Path, *, n_rows: int, ticks: Sequence[int],
              own: MTFamily, concordant: MTFamily | None) -> None:
    """Matched MT stream brackets and human-minus-GPT-4 in percentage points.

    If the concordant family is empty or identical to the own-order family, the
    adapter may omit its column; the accompanying caption must say which.
    """
    families = (own,) if concordant is None else (own, concordant)
    ks = sorted(own.human)
    with mpl.rc_context(style(PLOT_TYPE_BP)):
        fig = _figure(3.2)
        axes = fig.subplots(2, len(families), squeeze=False, sharey=False)
        diff_scales = []
        fig.suptitle('Shared response support · top ticks in % of scheduled judgments')
        for j, f in enumerate(families):
            if sorted(f.human) != ks:
                raise ValueError('MT families require the same displayed valuation budgets')
            upper, lower = axes[:, j]
            n = paired_layers(upper, f.human, f.gpt, difference=False, categorical=True)
            paired_layers(lower, f.human, f.gpt, difference=True, categorical=True)
            diff_scales.append((lower.get_ylim(), lower.get_yticks(),
                                [label.get_text() for label in lower.get_yticklabels()]))
            upper.set_title(f'({chr(97+j)}) {f.title}, n={n}', loc='left')
            lower.set_title(f'({chr(97+len(families)+j)}) Human minus GPT-4', loc='left')
            budget_axis(upper, shown=ks, ticks=ticks, n_rows=n_rows,
                        bottom=False, label=False, categorical=True)
            budget_axis(lower, shown=ks, ticks=ticks, n_rows=n_rows,
                        top=False, label=False, categorical=True)
            lower.set_xlabel('Reversed judgments, k' if len(families) > 1 else
                             'Reversed judgments, k (evaluated grid)')
            upper.tick_params(bottom=False)
            if j:
                lower.set_ylabel('')
                lower.tick_params(labelleft=False)
                upper.tick_params(labelleft=False)
        if len(families) > 1:
            limits, marks, labels = max(diff_scales, key=lambda v: v[0][1])
            for ax in axes[1]:
                ax.set_ylim(*limits)
                ax.set_yticks(marks, labels)
        axes[0, 0].set_ylabel('Share of pairs')
        handles, labels = axes[0, 0].get_legend_handles_labels()
        fig.legend(handles, labels, loc='outside lower center', ncols=2,
                   frameon=False, handlelength=1)
        save_pdf(fig, destination, width_bp=FULL_WIDTH_BP)
