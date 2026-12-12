"""Shared physical-size styling for the study's vector displays."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from pathlib import Path

import matplotlib as mpl
from matplotlib.axes import Axes
from matplotlib.figure import Figure

INK = "#17222A"
MUTED = "#4B555D"
GRID = "#D4DCE1"
BLUE = "#005780"
ORANGE = "#9B4107"
FONT_BP = 9.2


def rc(font_bp: float = FONT_BP) -> mpl.rc_context:
    # TrueType output leaves figure text searchable in the integrated PDF.
    return mpl.rc_context({
        "font.family": "DejaVu Sans",
        "font.size": font_bp,
        "axes.labelsize": font_bp,
        "xtick.labelsize": font_bp,
        "ytick.labelsize": font_bp,
        "text.color": INK,
        "axes.labelcolor": INK,
        "axes.edgecolor": MUTED,
        "axes.linewidth": 0.55,
        "xtick.color": INK,
        "ytick.color": INK,
        "xtick.major.width": 0.55,
        "xtick.major.size": 2.5,
        "pdf.fonttype": 42,
        "savefig.transparent": False,
        "savefig.bbox": None,
    })


@dataclass(frozen=True)
class Estimate:
    """One experiment-owned estimate, with optional interval (not calculated here)."""

    value: float | None
    low: float | None = None
    high: float | None = None

    def __post_init__(self) -> None:
        if any(not isfinite(v) for v in (self.value, self.low, self.high) if v is not None):
            raise ValueError("display estimates must be finite or None")
        if (self.low is None) != (self.high is None):
            raise ValueError("a two-sided interval must have both limits or neither")
        if self.low is not None and (self.value is None or self.low > self.high):
            raise ValueError("interval limits must be ordered and accompany a defined estimate")

    def values(self) -> tuple[float, ...]:
        return tuple(v for v in (self.value, self.low, self.high) if v is not None)

    def validate_range(self, minimum: float, maximum: float, label: str) -> None:
        if any(not minimum <= v <= maximum for v in self.values()):
            raise ValueError(f"{label} outside [{minimum}, {maximum}]: {self}")


def horizontal_measure(
    ax: Axes,
    estimate: Estimate,
    y: float,
    *,
    color: str,
    marker: str,
    open_marker: bool = False,
    factor: float = 100,
) -> None:
    if estimate.value is None:
        return
    if estimate.low is not None:
        ax.hlines(y, estimate.low * factor, estimate.high * factor, color=color, lw=1, zorder=3)
    ax.plot(
        estimate.value * factor, y, marker=marker, color=color,
        markerfacecolor="white" if open_marker else color,
        markeredgewidth=0.9, markersize=3.6, linestyle="none", zorder=4,
    )


def write_pdf(fig: Figure, output: Path) -> None:
    if output.suffix != ".pdf":
        raise ValueError(f"figure output must be vector PDF: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    # Avoid bbox_inches='tight': it changes the actual print scale. No timestamps.
    fig.savefig(output, metadata={"CreationDate": None, "ModDate": None})
