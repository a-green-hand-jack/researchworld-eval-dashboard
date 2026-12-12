"""Shared visual grammar for the generated paper figures."""

from dataclasses import dataclass
from math import isfinite
from pathlib import Path

import matplotlib as mpl
from matplotlib.patches import FancyArrowPatch

# NeurIPS single-column text block. PDF coordinates use 72 bp/in, not TeX pt.
TEXT_WIDTH_IN = 5.5
INK = "#18252e"
MUTED = "#475662"
GRID = "#dbe1e4"
HUMAN = "#006789"
GPT = "#a3470c"
FOCUS = "#f2f5f6"


def paper_style():
    """Use with ``with``; leave the caller's Matplotlib configuration intact."""
    return mpl.rc_context({
        "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans"],
        "font.size": 9,
        "axes.labelsize": 9,
        "axes.titlesize": 9.5,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "legend.fontsize": 9,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.linewidth": 0.6,
        "text.color": INK,
        "axes.labelcolor": INK,
        "axes.edgecolor": MUTED,
        "xtick.color": INK,
        "ytick.color": INK,
        "pdf.fonttype": 42,
        "pdf.use14corefonts": False,
    })


def save_pdf(fig, path: Path):
    """Keep the authored page box so inclusion at 5.5 inches is scale 1."""
    with mpl.rc_context({"savefig.bbox": None, "pdf.fonttype": 42, "pdf.use14corefonts": False}):
        fig.savefig(path, format="pdf", metadata={"CreationDate": None, "ModDate": None})


@dataclass(frozen=True)
class LogicalBand:
    """Closed deterministic bounds; None means unavailable on that side.

    Only construct for a well-defined radius or a difference of finite radii.
    Baseline ties, proven impossibility and missing/not-run cases should have
    explicit row labels instead of being encoded as a band.
    """

    lower: float | None
    upper: float | None

    def __post_init__(self):
        if self.lower is None and self.upper is None:
            raise ValueError("no bound to plot")
        if any(x is not None and not isfinite(x) for x in (self.lower, self.upper)):
            raise ValueError("use None for an unavailable endpoint, not inf/NaN")
        if self.lower is not None and self.upper is not None and self.lower > self.upper:
            raise ValueError("logical lower endpoint exceeds upper endpoint")

    @property
    def exact(self):
        return self.lower == self.upper


def draw_band(ax, y, band: LogicalBand, *, color=INK):
    """Closed caps, an exact diamond, or a dashed extension to an arrow.

    The caller chooses the transform and limits *before* drawing. Known
    endpoints must be inside the plot; only the unknown side may run past it.
    An arrow represents an absent bound, never a proof of impossibility.
    """
    lo, hi = band.lower, band.upper
    xmin, xmax = ax.get_xlim()
    if not xmin < xmax or any(x is not None and not xmin < x < xmax for x in (lo, hi)):
        raise ValueError("all known endpoints need clearance from axis edges")
    if band.exact:
        ax.plot(lo, y, marker="D", color=color, markersize=4, linestyle="none", zorder=3)
        return
    if lo is not None and hi is not None:
        ax.plot([lo, hi], [y, y], color=color, linewidth=1.15, zorder=3)
    else:
        start, end = (hi, xmin) if lo is None else (lo, xmax)
        ax.add_patch(FancyArrowPatch((start, y), (end, y), arrowstyle="-|>",
                                    mutation_scale=7, shrinkA=0, shrinkB=2,
                                    linewidth=0.9, linestyle=(0, (2, 2)),
                                    color=color, zorder=3))
    for x in (lo, hi):
        if x is not None:
            ax.plot(x, y, marker="|", color=color, markersize=6,
                    markeredgewidth=1.0, linestyle="none", zorder=4)
