"""Shared styles and budget-axis layers for vector evidence figures.

Plot functions accept summarized, checked data; they never refit the model or
infer significance from how an interval appears in a figure.
"""

import math
from pathlib import Path
from typing import Mapping, Sequence

import matplotlib as mpl
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.ticker import PercentFormatter

from .decisions import Counts, difference_bracket

BLUE = '#0072B2'
ORANGE = '#A23E00'
GRAY = '#646464'


def style(type_floor: float) -> dict:
    """Use in an rc_context; point sizes are at the native export width."""
    if not math.isfinite(type_floor) or type_floor <= 0:
        raise ValueError('type_floor must be a positive finite point size')
    return {
        'font.family': 'serif',
        'font.serif': ['DejaVu Serif'],
        'font.size': type_floor,
        'axes.labelsize': type_floor,
        'axes.titlesize': type_floor + 0.5,
        'xtick.labelsize': type_floor,
        'ytick.labelsize': type_floor,
        'legend.fontsize': type_floor,
        'pdf.fonttype': 42,
        'ps.fonttype': 42,
        'svg.fonttype': 'none',
        'axes.spines.right': False,
        'axes.spines.top': False,
        'axes.spines.left': False,
        'axes.axisbelow': True,
        'grid.color': '#DCDCDC',
        'grid.linewidth': 0.55,
        'savefig.facecolor': 'white',
    }


def _budget_positions(budgets: Sequence[int], *, categorical: bool = False) -> list[float]:
    if not budgets or any(type(k) is not int or k < 0 for k in budgets):
        raise ValueError('expected nonempty integer edit budgets')
    if tuple(sorted(set(budgets))) != tuple(budgets):
        raise ValueError('edit budgets must be distinct and increasing')
    return list(range(len(budgets))) if categorical else [math.log2(1 + k) for k in budgets]


def budget_axis(ax: Axes, *, shown: Sequence[int], ticks: Sequence[int], n_rows: int,
                top: bool = True, bottom: bool = True, label: bool = True,
                categorical: bool = False, percent_ticks: Sequence[int] | None = None) -> None:
    """Label k and 100k/N on common log2(1+k) or evaluated-grid positions."""
    positions = _budget_positions(shown, categorical=categorical)
    if type(n_rows) is not int or n_rows <= 0 or shown[-1] > n_rows:
        raise ValueError('budget axis needs its actual positive scheduled row count')
    if not set(ticks) <= set(shown):
        raise ValueError('ticks must name evaluated budgets')
    _budget_positions(ticks)  # validate order and uniqueness even for sparse ticks
    pos = dict(zip(shown, positions))
    xs = [pos[k] for k in ticks]
    # Leave room on both sides for offset paired markers and terminal caps.
    pad = max(0.45, 0.045 * (positions[-1] - positions[0]))
    ax.set_xlim(positions[0] - pad, positions[-1] + pad)
    ax.set_xticks(xs, labels=[str(k) for k in ticks] if bottom else [''] * len(xs))
    if bottom and label:
        ax.set_xlabel('Reversed judgments, k' if categorical else
                      'Reversed judgments, k (log-spaced)')
    if top:
        secondary = ax.secondary_xaxis('top')
        top_ticks = ticks if percent_ticks is None else percent_ticks
        _budget_positions(top_ticks)
        if not set(top_ticks) <= set(shown):
            raise ValueError('percentage ticks must name evaluated budgets')
        for digits in (2, 3, 4, 5, 6):
            labels = [f'{100*k/n_rows:.{digits}f}'.rstrip('0').rstrip('.') for k in top_ticks]
            if len(set(labels)) == len(top_ticks) and all(k == 0 or s != '0'
                                                          for k, s in zip(top_ticks, labels)):
                break
        else:
            raise ValueError('top axis percent ticks cannot be distinguished')
        secondary.set_xticks([pos[k] for k in top_ticks], labels=labels)
        if label:
            secondary.set_xlabel('Budget (% of scheduled judgments)')
    ax.tick_params(axis='y', length=0)
    ax.grid(axis='y')


def _check_counts(data: Mapping[int, Counts]) -> tuple[list[int], list[float], int]:
    ks = sorted(data)
    x = _budget_positions(ks)
    ns = {point.total for point in data.values()}
    if len(ns) != 1 or not min(ns):
        raise ValueError('nonempty fixed denominator required over all budgets')
    pairs = list(zip(ks, ks[1:]))
    if any(data[a].witnessed > data[b].witnessed or data[a].stable < data[b].stable
           for a, b in pairs):
        raise ValueError('at-most budget decisions must propagate monotonically')
    return ks, x, ns.pop()


def decision_layers(ax: Axes, data: Mapping[int, Counts]) -> int:
    """Bounded snapshot susceptibility. Markers delimit evaluated budgets."""
    ks, x, n = _check_counts(data)
    los, his = zip(*(tuple(map(float, data[k].bracket())) for k in ks))
    ax.fill_between(x, los, his, facecolor='#E2E2E2', zorder=1, label='Unresolved')
    # Draw the upper bound underneath so coincident bounds still show a marker.
    ax.plot(x, his, linestyle='--', color=GRAY, marker='o', markersize=5,
            markerfacecolor='white', linewidth=1.1, label='Not ruled out', zorder=3)
    ax.plot(x, los, linestyle='-', color=BLUE, marker='.', markersize=4,
            linewidth=1.1, label='Witnessed', zorder=4)
    ax.set_ylim(-0.04, 1.04)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1])
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    return n


def _interval_layer(ax: Axes, x: Sequence[float], lo: Sequence[float], hi: Sequence[float],
                    *, color: str, marker: str, label: str) -> None:
    # No midpoint estimator: endpoint caps and stems express the whole bracket.
    ax.vlines(x, lo, hi, colors=color, linewidth=1.15)
    ax.plot(x, lo, linestyle='none', marker=marker, ms=5, color=color, label=label)
    ax.plot(x, hi, linestyle='none', marker=marker, ms=5, color=color)
    ax.plot(x, hi, linestyle='none', marker='_', ms=7, color=color)
    ax.plot(x, lo, linestyle='none', marker='_', ms=7, color=color)


def paired_layers(ax: Axes, human: Mapping[int, Counts], gpt: Mapping[int, Counts], *,
                  difference: bool, categorical: bool = False) -> int:
    """Plot matched-family brackets, optionally differenced (human minus GPT-4)."""
    ks, _, n = _check_counts(human)
    x = _budget_positions(ks, categorical=categorical)
    g_ks, _, g_n = _check_counts(gpt)
    if ks != g_ks or n != g_n:
        raise ValueError('paired layers need identical budgets and denominator')
    if difference:
        lo, hi = zip(*(tuple(map(float, difference_bracket(human[k], gpt[k]))) for k in ks))
        ax.axhline(0, color=GRAY, linestyle='--', linewidth=1, zorder=2)
        _interval_layer(ax, x, lo, hi, color=BLUE, marker='o', label='Human minus GPT-4')
        peak = max(max(map(abs, lo)), max(map(abs, hi)))
        step_counts = max(1, math.ceil((peak * n - 1e-12) / 3))
        step = step_counts / n
        extent = max(step_counts, math.ceil(peak * n - 1e-12))
        ticks = [i * step for i in range(-(extent // step_counts), extent // step_counts + 1)]
        lim = extent / n + 0.25 * step
        ax.set_ylim(-lim, lim)
        ax.set_yticks(ticks, [f'{100*v:.3g}'.replace('-', '−') for v in ticks])
        ax.set_ylabel('Difference (pp)')
    else:
        # Offset by less than one quarter of the smallest log spacing: keep the
        # two streams distinct even when their exact endpoints coincide.
        shift = min(0.13, 0.23 * min((b - a for a, b in zip(x, x[1:])), default=1))
        for data, offset, color, marker, label in ((human, -shift, BLUE, 'o', 'Human'),
                                                   (gpt, shift, ORANGE, 's', 'GPT-4')):
            lo, hi = zip(*(tuple(map(float, data[k].bracket())) for k in ks))
            _interval_layer(ax, [v + offset for v in x], lo, hi,
                            color=color, marker=marker, label=label)
        ax.set_ylim(-0.04, 1.04)
        ax.set_yticks([0, 0.25, 0.5, 0.75, 1])
        ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    return n


def save_pdf(fig: Figure, destination: Path, *, width_bp: float) -> None:
    """Export at the placement width (PDF/PostScript big points = 1/72 inch)."""
    if not math.isfinite(width_bp) or width_bp <= 0:
        raise ValueError('export width must be a positive finite number')
    if not math.isclose(72 * fig.get_figwidth(), width_bp, abs_tol=0.01):
        raise ValueError('figure must be laid out natively at placement width')
    if destination.suffix != '.pdf':
        raise ValueError('expected a vector PDF destination')
    destination.parent.mkdir(parents=True, exist_ok=True)
    # No bbox_inches='tight': cropping the MediaBox changes the scaling in TeX.
    with mpl.rc_context({'savefig.bbox': None}):
        fig.savefig(destination, format='pdf',
                    metadata={'Creator': 'Ranking audit display generator',
                              'CreationDate': None, 'ModDate': None})
