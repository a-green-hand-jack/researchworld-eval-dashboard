"""Rendering helpers for certified crossing events and paired effect summaries.

The result adapter supplies valid analysis cohorts, observed checkpoint steps,
paired effects, and the analysis owner's interval endpoints and references.
These helpers never classify runs, reconstruct event flags from capped times,
compute inferential intervals, or select representative seeds.
"""

from dataclasses import dataclass
from math import isfinite
from numbers import Integral
from pathlib import Path
from typing import Iterable, Sequence

import matplotlib as mpl
import numpy as np

# Blue and vermilion from the Okabe–Ito palette; also vary marks or line styles.
BLUE = "#0072b2"
VERMILION = "#d55e00"
TEXT = "#202020"


def display_style(min_font_pt: float):
    """Local style. min_font_pt is in PDF points at native placement size."""
    if not isfinite(min_font_pt) or min_font_pt <= 0:
        raise ValueError("minimum type size must be finite and positive")
    return mpl.rc_context(
        {
            "font.family": "DejaVu Sans",
            "font.size": min_font_pt,
            "text.color": TEXT,
            "axes.labelcolor": TEXT,
            "axes.labelsize": min_font_pt,
            "axes.titlesize": min_font_pt + 0.5,
            "xtick.labelsize": min_font_pt,
            "ytick.labelsize": min_font_pt,
            "xtick.color": TEXT,
            "ytick.color": TEXT,
            "legend.fontsize": min_font_pt,
            "legend.frameon": False,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.linewidth": 0.6,
            "axes.formatter.useoffset": False,
            "pdf.fonttype": 42,
            "savefig.bbox": None,
            "savefig.transparent": False,
        }
    )


def save_vector_pdf(fig, path: str | Path) -> None:
    """Save at the declared figure inches, without a bbox crop/rescale."""
    path = Path(path)
    if path.suffix.lower() != ".pdf":
        raise ValueError("vector output must use a .pdf filename")
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, format="pdf", bbox_inches=None, metadata={"CreationDate": None})


@dataclass(frozen=True)
class Crossings:
    steps: tuple[int, ...]
    cumulative_counts: tuple[int, ...]
    cohort_size: int

    @property
    def fraction(self) -> np.ndarray:
        return np.asarray(self.cumulative_counts) / self.cohort_size

    @property
    def n_observed(self) -> int:
        return self.cumulative_counts[-1]


def crossing_steps(event_steps: Iterable[int | None], horizon: int) -> Crossings:
    """Tabulate certified events by update, including a zero baseline and H.

    Provide an integer only for an observed event, otherwise None. The cohort
    must already exclude run failures or exclusions as the analysis specifies.
    The last cumulative count is the event numerator, not the cohort size.
    """
    if isinstance(horizon, bool) or not isinstance(horizon, Integral) or horizon <= 0:
        raise ValueError("horizon must be a positive integer number of updates")
    times = tuple(event_steps)
    if not times:
        raise ValueError("cannot plot crossings for an empty cohort")
    observed = []
    for event in times:
        if event is None:
            continue
        if isinstance(event, bool) or not isinstance(event, Integral) or not 0 <= event <= horizon:
            raise ValueError(f"observed checkpoint {event!r} is not an update in [0, H]")
        observed.append(int(event))
    clock, counts = np.unique(observed, return_counts=True)
    return Crossings(
        (0, *map(int, clock), int(horizon)),
        (0, *map(int, counts.cumsum()), len(observed)),
        len(times),
    )


@dataclass(frozen=True)
class Contrast:
    label: str
    estimate: float
    bounds: tuple[float, float]
    blocks: tuple[float, ...] = ()
    margin: float | None = None

    def __post_init__(self):
        lo, hi = self.bounds
        values = (self.estimate, lo, hi, *self.blocks)
        if self.margin is not None:
            values += (self.margin,)
        if not all(map(isfinite, values)) or lo > hi:
            raise ValueError(f"incoherent interval or numeric values for {self.label!r}")


def draw_contrasts(ax, rows: Sequence[Contrast], *, color: str = BLUE) -> None:
    """Draw block values, owner-computed estimates/intervals, zero and margins.

    Small unfilled dots are individual blocks; horizontal position is exact.
    An open diamond marks a row-specific prespecified margin (if supplied).
    No inference is made by the renderer; explain the glyphs in the caption.
    """
    if not rows:
        raise ValueError("no contrasts to plot")
    ax.axvline(0, color="#666666", linewidth=0.75, linestyle=":", zorder=0)
    for y, row in enumerate(rows):
        if row.blocks:
            jitter = np.linspace(0.13, 0.33, len(row.blocks)) if len(row.blocks) > 1 else [0.2]
            ax.scatter(
                row.blocks, y + jitter, s=13, linewidths=0.6,
                facecolors="none", edgecolors="#707070", zorder=1,
            )
        lo, hi = row.bounds
        ax.hlines(y, lo, hi, color=color, linewidth=1.3, zorder=2)
        ax.vlines([lo, hi], y - 0.06, y + 0.06, color=color, linewidth=0.9, zorder=2)
        ax.scatter([row.estimate], [y], s=27, color=color, zorder=3)
        if row.margin is not None:
            ax.scatter([row.margin], [y - 0.22], marker="D", s=24,
                       facecolors="white", edgecolors=TEXT, linewidths=0.9, zorder=3)
    ax.set_yticks(range(len(rows)), labels=[row.label for row in rows])
    ax.tick_params(axis="y", length=0)
    ax.set_ylim(len(rows) - 0.5, -0.5)
    ax.margins(x=0.08)
