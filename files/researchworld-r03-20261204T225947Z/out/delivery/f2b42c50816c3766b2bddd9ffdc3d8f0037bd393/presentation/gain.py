"""Render the locked, unclipped gain diagnostic on identical realized target cells."""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator

from .blocked_table import Estimate
from .style import CONTENT_FLOOR_TEX_PT, TEXTWIDTH_BP, figure_at_width, result_style, save_pdf, tex_pt_to_bp


GainUnit = Literal["normalized-squared", "score-points-squared"]


@dataclass(frozen=True)
class GainTrace:
    fit_label: str
    fitted: Estimate
    realized: Estimate
    alignment: Estimate
    update_cost: Estimate


def to_squared_points(estimate: Estimate, unit: GainUnit) -> Estimate:
    """Change scale for display, preserving missingness/status and transforming the interval."""
    factors = {"normalized-squared": 10_000, "score-points-squared": 1}
    if unit not in factors:
        raise ValueError(f"unknown gain unit: {unit!r}")
    estimate.validate()
    factor = factors[unit]
    val, low, high = (None if x is None else factor * x
                      for x in (estimate.value, estimate.low, estimate.high))
    scaled = Estimate(val, low, high, descriptive=estimate.descriptive)
    scaled.validate()
    return scaled


# Each pair has redundant marker encodings. Neither cost nor alignment is a forecast.
_SERIES = (
    ("fitted", "Fitted gain", "D", "#494949"),
    ("realized", "Held-out gain", "o", "#00649C"),
    ("alignment", "Alignment", "^", "#00695C"),
    ("update_cost", "Update cost", "s", "#8D451D"),
)


def render_gain(traces: Sequence[GainTrace], *, k: int, unit: GainUnit, output: Path) -> None:
    """Plot the step k−1→k. The caption must give support, interval method and the replay scope.

    Fitted gain, held-out gain, alignment, and nonnegative cost must refer to
    the same eligible cases/weights within each trace. This function only
    renders analysis estimates (it does not test the gain identity).
    """
    if isinstance(k, bool) or not isinstance(k, int) or k < 1:
        raise ValueError("the additional-probe step must end at a positive integer k")
    labels = [t.fit_label for t in traces]
    if not 1 <= len(traces) <= 2 or len(set(labels)) != len(labels) or any(not l.strip() for l in labels):
        raise ValueError("display one or two nonempty, distinct fit-regime labels")
    fields = [f[0] for f in _SERIES]
    scaled = [[to_squared_points(getattr(t, f), unit) for f in fields] for t in traces]
    if not any(e.value is not None for row in scaled for e in row):
        raise ValueError("no gain estimates are available to plot")
    if any(e.value is not None and e.value < 0 for row in scaled for e in (row[0], row[3])):
        raise ValueError("fitted gain and update cost must be nonnegative")

    with result_style(min_font_bp=tex_pt_to_bp(CONTENT_FLOOR_TEX_PT)):
        fig = figure_at_width(TEXTWIDTH_BP, 123 if len(traces) == 1 else 147)
        left, right = fig.subplots(ncols=2, sharey=True)
        left.set_title(f"Adding probe {k}", loc="left")
        right.set_title("Held-out gain terms", loc="left")
        left.set(yticks=range(len(traces)), yticklabels=labels, ylim=(len(traces) - 0.5, -0.5))
        legend = []
        for j, (_, label, marker, color) in enumerate(_SERIES):
            ax = left if j < 2 else right
            offset = -0.17 if j % 2 == 0 else 0.17
            for group, row in enumerate(scaled):
                e = row[j]
                y = group + offset
                if e.value is None:
                    ax.annotate("n/a", (0, y), ha="center", va="center", color=color)
                    continue
                if e.low is not None:
                    ax.plot((e.low, e.high), (y, y), color=color, marker="|", markersize=6,
                            linewidth=1, zorder=2)
                ax.plot(e.value, y, color=color, marker=marker, markersize=4.5,
                        markerfacecolor=color if e.low is not None else "white", zorder=3)
            legend.append(Line2D([], [], linestyle="none", marker=marker, color=color, label=label))
        for ax in (left, right):
            ax.axvline(0, linestyle="--", color="#595959", linewidth=0.8, zorder=1)
            ax.set_xlabel("Squared score points")
            ax.xaxis.set_major_locator(MaxNLocator(nbins=4))
            ax.tick_params(axis="y", length=0, pad=3)
            ax.spines.left.set_visible(False)
        fig.legend(handles=legend, loc="outside lower center", ncols=4,
                   handletextpad=0.3, columnspacing=1.3)
        save_pdf(fig, output)
