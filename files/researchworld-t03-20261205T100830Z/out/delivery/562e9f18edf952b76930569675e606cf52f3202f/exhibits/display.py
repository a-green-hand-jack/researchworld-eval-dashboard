"""Presentation-only primitives: format supplied results, never estimate them."""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal
import math

import matplotlib as mpl
from matplotlib.axes import Axes
from matplotlib.figure import Figure

# Ink colors selected for light backgrounds; use distinct shapes/styles as well.
COLORS = {"blue": "#006DA8", "orange": "#AB4600", "green": "#00775E", "ink": "#232323"}
_TEX = {
    "\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "&": r"\&", "%": r"\%",
    "$": r"\$", "#": r"\#", "_": r"\_", "^": r"\textasciicircum{}", "~": r"\textasciitilde{}",
    "<": r"\textless{}", ">": r"\textgreater{}",
}


def tex_escape(text: str) -> str:
    return "".join(_TEX.get(c, c) for c in text)


def format_value(value: float | None, *, unit: Literal["native", "percent", "pp"] = "native",
                 places: int = 2, tex: bool = False, signed: bool = False) -> str:
    """Units are in the heading/axis; percent/pp inputs are fractions.

    Print exact zero as 0 and undefined as an em dash. Small nonzero values use
    scientific notation when fixed decimals would round them to zero.
    """
    if unit not in {"native", "percent", "pp"} or places < 0:
        raise ValueError("unrecognized unit or invalid precision")
    if value is None:
        return r"\textemdash{}" if tex else "—"
    x = float(value) * (100 if unit in {"percent", "pp"} else 1)
    if not math.isfinite(x):
        raise ValueError("nonfinite result; explicitly normalize unavailable values to None")
    if x == 0:
        return "0"
    sign = "−" if x < 0 else "+" if signed else ""
    if tex and x < 0:
        sign = "-"
    a = abs(x)
    number = f"{a:.{places}f}"
    if float(number) != 0:
        return f"${sign}{number}$" if tex else sign + number
    coefficient, exponent = f"{a:.2e}".split("e")
    coefficient = coefficient.rstrip("0").rstrip(".")
    exponent = int(exponent)
    if tex:
        return rf"${sign}{coefficient}\times 10^{{{exponent}}}$"
    e = str(exponent).translate(str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹"))
    return f"{sign}{coefficient} × 10{e}"


@dataclass(frozen=True)
class Estimate:
    point: float | None
    low: float | None = None
    high: float | None = None
    interval: str | None = None

    def __post_init__(self) -> None:
        if any(x is not None and not math.isfinite(x) for x in (self.point, self.low, self.high)):
            raise ValueError("estimates must be finite or explicitly missing")
        # One-sided intervals are represented as a single finite endpoint.
        if self.low is not None or self.high is not None:
            if not self.interval or self.point is None:
                raise ValueError("an interval requires a point estimate and a named method")
        if self.low is not None and self.high is not None and self.low > self.high:
            raise ValueError("inverted endpoints")


def point_interval(ax: Axes, y: float, result: Estimate, *, color: str,
                   marker: str = "o", size: float = 4, zorder: float = 3) -> None:
    """Draw a two-sided interval and point separately (interval need not straddle point).

    A missing estimate has no glyph. Label its missing support in the companion
    data table. One-sided bounds have their own display and must not enter here.
    """
    if (result.low is None) != (result.high is None):
        raise ValueError("use the directional-bound display for one-sided bounds")
    if result.point is None:
        return
    if result.low is not None:
        ax.plot([result.low, result.high], [y, y], color=color, lw=1, zorder=zorder)
        ax.plot([result.low, result.high], [y, y], linestyle="none", marker="|",
                color=color, markersize=3, zorder=zorder)
    ax.plot(result.point, y, color=color, marker=marker, markersize=size,
            markeredgewidth=0.55, markeredgecolor="white", linestyle="none", zorder=zorder + 1)


def figure_style(type_pt: float) -> dict:
    """Config for figures drawn at final width; no inset text below type_pt."""
    if not math.isfinite(type_pt) or type_pt <= 0:
        raise ValueError("type size must be positive")
    return {
        "font.family": "DejaVu Sans", "font.size": type_pt, "pdf.fonttype": 42,
        "axes.labelsize": type_pt, "axes.titlesize": type_pt + 0.5,
        "legend.fontsize": type_pt, "legend.title_fontsize": type_pt,
        "xtick.labelsize": type_pt, "ytick.labelsize": type_pt,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.axisbelow": True, "axes.linewidth": 0.6, "grid.linewidth": 0.5,
        "text.color": COLORS["ink"], "axes.labelcolor": COLORS["ink"],
        "xtick.color": COLORS["ink"], "ytick.color": COLORS["ink"],
        "savefig.bbox": "standard",
    }


def save_pdf(fig: Figure, path: Path) -> None:
    """Keep the authored MediaBox to avoid accidental downscaling at placement."""
    path = Path(path)
    if path.suffix.lower() != ".pdf":
        raise ValueError("expected a PDF asset")
    path.parent.mkdir(parents=True, exist_ok=True)
    with mpl.rc_context({"savefig.bbox": "standard", "pdf.fonttype": 42}):
        fig.savefig(path, format="pdf", metadata={"CreationDate": None, "ModDate": None})
