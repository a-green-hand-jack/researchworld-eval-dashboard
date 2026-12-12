"""Display-only helpers for the simplex coverage–burden study.

Inputs are proportions (gaps are signed differences of proportions). Do not
estimate coverage, select policies, form intervals, or synthesize missing data here.
"""

from dataclasses import dataclass
from math import isfinite
import os


# ICML 2027 official column/text widths, in PDF (PostScript) points.
COLUMN_WIDTH_BP = 234
FULL_WIDTH_BP = 486
# PGF passes the numerical value through as TeX pt (72.27/in), so round
# upward to keep the rendered value at least 9 PDF points (72/in).
FIGURE_FONT_BP = 9
_PGF_POINTS_PER_BP = 72.27 / 72


@dataclass(frozen=True)
class Style:
    label: str
    color: str
    marker: str
    line: object = "-"


# Distinct markers and line patterns supplement color. Keep IDs and the visual
# mapping fixed across the main displays and the appendix.
METHODS = {
    "quota": Style("Face quota", "#00699b", "o"),
    "strict": Style("Strict facewise", "#3f3f3f", "s", (0, (5, 2))),
    "raw_union": Style("Raw weighted union", "#a94f00", "^", (0, (2, 1))),
    "offset_union": Style("Tune-offset weighted union", "#9c326c", "D", (0, (5, 1, 1, 1))),
    "pooled_density": Style("Pooled density", "#565c97", "x", (0, (3, 2))),
    "pooled_tv": Style("Pooled TV", "#257d82", "+", (0, (1, 1))),
    "two_stage": Style("Support then shape", "#526c22", "P", (0, (2, 2, 1, 2))),
    "count_aware": Style("Count-aware ranks", "#00699b", "v", (0, (1, 1))),
}
ORACLES = {
    "free_face": Style("Known density: free-face", "#333333", "", (0, (7, 2))),
    "shared_threshold": Style("Known density: shared threshold", "#333333", "", (0, (1, 1))),
}


def _finite(value):
    if not isfinite(value):
        raise ValueError(f"expected a finite value or explicit None, got {value!r}")
    return value


@dataclass(frozen=True)
class Interval:
    """A supplied point estimate and bounds; None denotes unavailable, never zero.

    Bounds need not be symmetric or both available (e.g., a frontier may lack
    a conservative upper bound). A no-estimate row may still have a bound.
    """

    estimate: float | None
    lower: float | None
    upper: float | None

    def __post_init__(self):
        for value in (self.estimate, self.lower, self.upper):
            if value is not None:
                _finite(value)
        if self.lower is not None and self.upper is not None and self.lower > self.upper:
            raise ValueError("interval has reversed bounds")

    def in_domain(self, lower=0, upper=1):
        for value in (self.estimate, self.lower, self.upper):
            if value is not None and not (lower <= value <= upper):
                raise ValueError(f"{value!r} outside display domain [{lower}, {upper}]")
        return self


def format_pct(value, *, signed=False, tex=False, digits=1):
    """Format 100*value without a suffix; the display must name % or pp.

    Most values use fixed precision. A very small nonzero value gets extra
    digits or visible scientific notation rather than rendering as +/-0.0.
    """
    if not isinstance(digits, int) or not 0 <= digits <= 3:
        raise ValueError("digits must be between zero and three")
    if value is None:
        return r"\textemdash{}" if tex else "—"
    value = _finite(value * 100)
    mag = abs(value)
    sign = "-" if value < 0 else ("+" if signed and value > 0 else "")
    for width in range(digits, 4):
        text = f"{mag:.{width}f}"
        if not mag or float(text):
            return f"${sign}{text}$" if tex else f"{sign.replace('-', '−')}{text}"
    mantissa, exponent = f"{mag:.1e}".split("e")
    exponent = int(exponent)
    if tex:
        # Use the cell's full math size for the exponent at native placement.
        return rf"${sign}{mantissa}\times 10^{{\textstyle {exponent}}}$"
    superscript = str(exponent).translate(str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹"))
    return f"{sign.replace('-', '−')}{mantissa}×10{superscript}"


def format_interval(interval, *, signed=False, tex=False, digits=1):
    fmt = lambda value: format_pct(value, signed=signed, tex=tex, digits=digits)
    out = fmt(interval.estimate)
    if interval.lower is None and interval.upper is None:
        return out
    return f"{out} [{fmt(interval.lower)}, {fmt(interval.upper)}]"


def axes_style(font_pt):
    """Matplotlib rc context; all typography at least font_pt at natural size."""
    _finite(font_pt)
    if font_pt <= 0:
        raise ValueError("font size must be positive")
    font_pt = round(font_pt * _PGF_POINTS_PER_BP + 0.01, 2)
    return {
        "font.family": "serif",
        "font.size": font_pt,
        "pgf.texsystem": "pdflatex",
        "pgf.rcfonts": False,
        "pgf.preamble": r"\usepackage[T1]{fontenc}\usepackage{mathptmx}",
        "axes.formatter.use_mathtext": False,
        "axes.labelsize": font_pt,
        "axes.titlesize": font_pt,
        "figure.titlesize": font_pt,
        "figure.labelsize": font_pt,
        "xtick.labelsize": font_pt,
        "ytick.labelsize": font_pt,
        "legend.fontsize": font_pt,
        "legend.title_fontsize": font_pt,
        "axes.unicode_minus": False,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.linewidth": 0.7,
        "axes.grid": True,
        "axes.axisbelow": True,
        "grid.color": "#dddddd",
        "grid.linewidth": 0.5,
        "savefig.facecolor": "white",
    }


def save_vector(fig, path):
    """Preserve the physical canvas; tight crop would change placed type size."""
    if path.suffix != ".pdf":
        raise ValueError("vector paper figures must use a .pdf path")
    path.parent.mkdir(parents=True, exist_ok=True)
    # This compiles a standalone asset, not the manuscript. PGF/pdflatex
    # embeds real Type 1 text; Matplotlib's direct PDF backend does not.
    had_epoch = "SOURCE_DATE_EPOCH" in os.environ
    os.environ.setdefault("SOURCE_DATE_EPOCH", "0")
    try:
        fig.savefig(path, format="pdf", backend="pgf", bbox_inches=None,
                    metadata={"CreationDate": None, "ModDate": None})
    finally:
        if not had_epoch:
            del os.environ["SOURCE_DATE_EPOCH"]
