"""Draw paired native-clock values and analysis-owned horizon-state counts."""

from collections import Counter
from dataclasses import dataclass
import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np

from plot_style import GRID, HELD, TRAIN, WIDTH_IN, context, update_axis


# Deliberately normalized internal labels: an input adapter must map the
# analysis-owned statuses explicitly, not recreate completed-delay rules.
STATES = ("delay", "both_no_delay", "fit_only", "held_only", "neither", "incomplete")
HEADERS = ("Width", "Completed\ndelay", "Both,\nno delay", "Fit\nonly", "Held-out\nonly", "No\nevent", "Incomplete", "Total")
SYMBOLS = {
    # (narrow is capped, wide is capped) -> label, marker, stroke, fill
    (False, False): ("Both observed", "o", TRAIN, TRAIN),
    (True, False): ("Narrow capped", ">", HELD, "none"),
    (False, True): ("Wide capped", "^", HELD, "none"),
    (True, True): ("Both capped", "s", "#535058", "none"),
}


@dataclass(frozen=True)
class Pair:
    block: str
    narrow: float
    wide: float
    narrow_capped: bool
    wide_capped: bool


def check_pairs(pairs, horizon):
    if len(set(p.block for p in pairs)) != len(pairs):
        raise ValueError("duplicate paired block on one clock")
    for p in pairs:
        for value, capped in ((p.narrow, p.narrow_capped), (p.wide, p.wide_capped)):
            if not 0 <= value <= horizon or (capped and value != horizon):
                raise ValueError(f"invalid restricted clock or cap flag for block {p.block}")


def clocks(ax, pairs, horizon, title, linear_to, fit_window=None):
    shown_through = horizon if fit_window is None else fit_window
    if fit_window is not None:
        if not 0 < fit_window < horizon or any(max(p.narrow, p.wide) > fit_window for p in pairs):
            raise ValueError("fit-only display window must include every plotted pair")
    if linear_to is not None:
        for setter in (ax.set_xscale, ax.set_yscale):
            setter("symlog", linthresh=linear_to)
    # Give cap-centered markers room at the top/right even on nonlinear axes.
    transform = ax.xaxis.get_transform()
    end = transform.transform(np.array([shown_through]))[0]
    domain = transform.inverted().transform(np.array([-0.035 * end, 1.065 * end]))
    ax.set_xlim(*domain)
    ax.set_ylim(*domain)
    for axis in (ax.xaxis, ax.yaxis):
        update_axis(axis, shown_through, linear_to)
    ax.tick_params(length=2.6, pad=2.7)
    ax.grid(color=GRID, linewidth=.45)
    ax.plot([0, shown_through], [0, shown_through], color="#73777c", linewidth=.85, zorder=2)
    if fit_window is None:
        ax.axhline(horizon, color="#73777c", linewidth=.8, linestyle=":", zorder=2)
        ax.axvline(horizon, color="#73777c", linewidth=.8, linestyle=":", zorder=2)
    groups = Counter((p.narrow, p.wide, p.narrow_capped, p.wide_capped) for p in pairs)
    for (narrow_cap, wide_cap), (_, marker, stroke, fill) in SYMBOLS.items():
        xy = [(x, y, n) for (x, y, nc, wc), n in groups.items() if (nc, wc) == (narrow_cap, wide_cap)]
        if xy:
            x, y, n = zip(*xy, strict=True)
            areas = [(22 if fill == "none" else 13) * (1 + math.log2(m)) for m in n]
            ax.scatter(x, y, marker=marker, s=areas, edgecolors=stroke, facecolors=fill,
                       linewidths=.9 if fill == "none" else .3, zorder=4)
    if fit_window is not None and 0 < len(groups) <= 3:
        for (x, y, _, _), n in groups.items():
            ax.annotate(str(n), (x, y), xytext=(0, 7), textcoords="offset points", ha="center", va="bottom")
    if not pairs:
        ax.text(.5, .45, "No evaluable pairs", transform=ax.transAxes, ha="center",
                bbox={"facecolor": "white", "edgecolor": "none"})
    ax.set_title(f"{title} (n={len(pairs)})", loc="left", weight="bold", pad=4)


def state_counts(ax, counts, horizon):
    if not 1 <= len(counts) <= 4:
        raise ValueError("figure layout supports one to four native widths")
    ax.set_axis_off()
    x = (.051, .188, .334, .465, .595, .710, .835, .959)
    ax.text(0, .99, f"C   Outcomes by {horizon:,} updates", transform=ax.transAxes,
            fontsize=10, weight="bold", va="top")
    for label, column in zip(HEADERS, x, strict=True):
        ax.text(column, .62, label, transform=ax.transAxes, ha="center", va="center", linespacing=.94)
    ax.plot([0, 1], [.464, .464], color="#747a80", linewidth=.55, transform=ax.transAxes)
    for i, (width, row) in enumerate(sorted(counts.items())):
        if set(row) != set(STATES) or any(not isinstance(n, int) or n < 0 for n in row.values()):
            raise ValueError(f"invalid assigned outcome counts for width {width}")
        row_total = sum(row.values())
        if row_total <= 0:
            raise ValueError(f"no allocated runs for width {width}")
        values = (width, *(row[state] for state in STATES), row_total)
        y = .382 - .122 * i
        for value, column in zip(values, x, strict=True):
            ax.text(column, y, f"{value:d}", transform=ax.transAxes, ha="center", va="center")


def figure(narrow_width, wide_width, horizon, fit_pairs, held_pairs, counts, *, linear_to=None, fit_window=None):
    """Make the main native display. Only paired values supplied by analysis enter A/B."""
    if not 0 < narrow_width < wide_width or horizon <= 0:
        raise ValueError("invalid width contrast or horizon")
    if set((narrow_width, wide_width)) - counts.keys():
        raise ValueError("state counts must cover both comparison widths")
    if linear_to is not None and not 0 < linear_to < horizon:
        raise ValueError("symlog transition must lie inside the common horizon")
    if fit_window is not None and linear_to is not None:
        raise ValueError("use linear axes when showing different fit and held-out ranges")
    for pairs in (fit_pairs, held_pairs):
        check_pairs(pairs, horizon)
    with context():
        fig = plt.figure(figsize=(WIDTH_IN, 4.08))
        ax_left = fig.add_axes((.132, .515, .351, .414))
        ax_right = fig.add_axes((.591, .515, .351, .414))
        clocks(ax_left, fit_pairs, horizon, "A   Train fit", linear_to, fit_window)
        clocks(ax_right, held_pairs, horizon, "B   Held-out clock", linear_to)
        if fit_window is None:
            ax_right.tick_params(labelleft=False)
        ax_left.set_ylabel(f"Width {wide_width} (updates)", fontsize=10)
        xlabel = f"Width {narrow_width} (updates)"
        if linear_to is not None:
            xlabel += f"   ·   Both axes symlog, linear to {linear_to:,}"
        if fit_window is not None:
            xlabel += "   ·   Different axis ranges in A and B"
        fig.supxlabel(xlabel, y=.425, fontsize=10)
        handles = [Line2D([], [], marker=marker, color=stroke, markerfacecolor=fill,
                          markersize=4.8, linewidth=0) for _, marker, stroke, fill in SYMBOLS.values()]
        fig.legend(handles, [s[0] for s in SYMBOLS.values()], loc="center", bbox_to_anchor=(.51, .372),
                   ncol=4, frameon=False, columnspacing=1.0, handletextpad=.35, handlelength=.85)
        state_counts(fig.add_axes((.045, .014, .906, .325)), counts, horizon)
    return fig
