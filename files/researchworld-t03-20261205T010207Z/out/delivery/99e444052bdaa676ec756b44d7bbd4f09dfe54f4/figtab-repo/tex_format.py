"""Small TeX table-formatting helpers; all inputs are already computed."""

from __future__ import annotations

from decimal import Decimal
from math import isfinite

SPECIAL = {
    "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}",
    "~": r"\textasciitilde{}", "^": r"\textasciicircum{}", "\\": r"\textbackslash{}",
    "−": "-", "–": "--", "—": "---", "≤": r"\ensuremath{\leq}", "≥": r"\ensuremath{\geq}",
}


def escape(label: str) -> str:
    """Escape a plain label; do not treat analysis metadata as TeX source."""
    return "".join(SPECIAL.get(char, char) for char in " ".join(label.split()))


def count_tex(value: int) -> str:
    if type(value) is not int or value < 0:
        raise ValueError(f"Expected a nonnegative count, got {value!r}")
    return f"{value:,}".replace(",", "{,}")


def proportion_tex(value: float, *, digits: int = 1) -> str:
    """Format a percentage with no percent sign (unit belongs in the header)."""
    if not isfinite(value) or not 0 <= value <= 1:
        raise ValueError(f"Expected a finite proportion, got {value!r}")
    scaled = Decimal(str(value)) * 100
    rendered = f"{scaled:.{digits}f}"
    unit = Decimal(10) ** -digits
    if 0 < scaled < unit and Decimal(rendered) == 0:
        return rf"\ensuremath{{<{unit:.{digits}f}}}"
    if 100 - unit < scaled < 100 and Decimal(rendered) == 100:
        return rf"\ensuremath{{>{100 - unit:.{digits}f}}}"
    return rendered


def time_ms_tex(value: float) -> str:
    """Keep useful timing precision without displaying a positive time as zero."""
    if not isfinite(value) or value <= 0:
        raise ValueError(f"Expected a positive measured runtime, got {value!r}")
    if value >= 100:
        return f"{value:,.0f}".replace(",", "{,}")
    if value >= 10:
        return f"{value:.1f}"
    if value >= 1:
        return f"{value:.2f}"
    if value < 0.001:
        return r"\ensuremath{<0.001}"
    return f"{value:.3f}"
