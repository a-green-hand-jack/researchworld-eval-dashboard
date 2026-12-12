"""Observed joint case frequencies (not estimators of individual risk)."""

from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from math import ceil, log2

import matplotlib as mpl
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.ticker import PercentFormatter

from display import COLORS, figure_style, save_pdf
from primary import ESTIMATORS, TYPE, WIDTH


STATUS = {
    "unique": ("Unique", "o", COLORS["blue"]),
    "tied": ("Tied", "^", COLORS["orange"]),
    "no_reason": ("No reason", "s", COLORS["green"]),
}


@dataclass(frozen=True)
class CaseFrequency:
    """Executed per-case counts; scheduled includes technical and no-reason outcomes."""
    scheduled: int
    faithful: int
    wrong: int
    technical: int
    no_reason: int
    exact_status: str

    def __post_init__(self):
        parts = (self.faithful, self.wrong, self.technical, self.no_reason)
        if self.scheduled <= 0 or any(n < 0 for n in parts) or self.scheduled != sum(parts):
            raise ValueError("case counts must exactly partition scheduled full calls")
        if self.exact_status not in STATUS:
            raise ValueError("missing or unknown exact reference status")


def joint_counts(cases: Sequence[CaseFrequency]) -> Counter:
    return Counter((Fraction(c.wrong, c.scheduled), Fraction(c.technical + c.no_reason, c.scheduled),
                    c.exact_status) for c in cases)


def _mark_area(count: int) -> float:
    return 10 + 7 * log2(count)


def _panel(ax, cases: Sequence[CaseFrequency] | None) -> None:
    if not cases:
        ax.text(0.5, 0.5, "Unavailable", transform=ax.transAxes, ha="center", va="center")
        return
    ax.plot([0, 1], [1, 0], color="#B5B5B5", lw=0.75, zorder=1)
    xy_status_counts = defaultdict(dict)
    for (x, y, kind), count in joint_counts(cases).items():
        xy_status_counts[x, y][kind] = count
    for (x, y), counts in xy_status_counts.items():
        kinds = [kind for kind in STATUS if kind in counts]
        for i, kind in enumerate(kinds):
            _, marker, color = STATUS[kind]
            # A small lateral dodge distinguishes different exact statuses at one coordinate.
            x_dodge = float(x) + (i - (len(kinds) - 1) / 2) * 0.036
            ax.scatter(x_dodge, y, s=_mark_area(counts[kind]), marker=marker,
                       color=color, edgecolor="white", linewidth=0.45, alpha=0.84, zorder=2)


def joint_frequency_figure(cells: dict[tuple[str, int], Sequence[CaseFrequency]], destination: Path) -> None:
    """One fit per file. Estimator columns and hard row cap rows share scales."""
    methods = [key for key in ESTIMATORS if any(k[0] == key for k in cells)]
    caps = sorted({cap for _, cap in cells})
    if not methods or not caps or any(k not in ESTIMATORS or cap <= 0 for k, cap in cells):
        raise ValueError("expected named estimator/cap cells")
    height = 1.06 + 1.63 * len(caps)
    high = max(0.1, ceil(10 * max((c.technical + c.no_reason) / c.scheduled
                                  for rows in cells.values() for c in rows)) / 10)
    with mpl.rc_context(figure_style(TYPE)):
        fig = Figure(figsize=(WIDTH, height))
        axes = fig.subplots(len(caps), len(methods), sharex=True, sharey=True, squeeze=False)
        fig.subplots_adjust(left=0.135, right=0.97, top=1 - 0.32 / height, bottom=0.94 / height,
                            wspace=0.23, hspace=0.32)
        for i, cap in enumerate(caps):
            for j, key in enumerate(methods):
                ax = axes[i, j]
                _panel(ax, cells.get((key, cap)))
                if i == 0:
                    ax.set_title(ESTIMATORS[key].label, weight="bold")
                if j == len(methods) - 1:
                    ax.text(0.96, 0.96, f"{cap:,} rows", ha="right", va="top", transform=ax.transAxes,
                            bbox=dict(facecolor="white", edgecolor="none", pad=0.5))
                ax.set(xlim=(-0.055, 1.06), ylim=(-0.065 * high, 1.08 * high),
                       xticks=(0, 0.5, 1), yticks=(0, 0.5 * high, high))
                ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
                ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        fig.text(0.55, 0.59 / height, "Wrong displays / scheduled calls", va="center", ha="center")
        fig.text(0.021, 0.53, "Nondisplays / scheduled calls", va="center", ha="center", rotation=90)
        handles = [Line2D([], [], marker=marker, ls="none", color=color, label=label, ms=4)
                   for label, marker, color in STATUS.values()]
        fig.legend(handles=handles, title="Exact reason status", ncol=len(handles), loc="center",
                   frameon=False, bbox_to_anchor=(0.55, 0.26 / height), handlelength=1.1)
        save_pdf(fig, destination)
        fig.clear()
