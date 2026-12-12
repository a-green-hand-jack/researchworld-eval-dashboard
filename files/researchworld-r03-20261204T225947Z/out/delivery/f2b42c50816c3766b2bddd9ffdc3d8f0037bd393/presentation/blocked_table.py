"""Format absolute losses and analysis-owned paired differences on fixed targets.

Inputs must already encode the desired evaluation regime and endpoint. In
particular, the worst-quarter endpoint is each policy's own upper-quarter
mean, and its paired interval should come from reranking each policy in each
paired draw. The formatter does not select rows, rank methods or form intervals.
"""

from collections.abc import Sequence
from dataclasses import dataclass
import math
from pathlib import Path


_LATEX_ESCAPE = {
    "\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "&": r"\&",
    "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_", "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}


def _label(text: str) -> str:
    if not text.strip() or "\n" in text or "\r" in text:
        raise ValueError("table labels must be nonempty and single-line")
    return "".join(_LATEX_ESCAPE.get(c, c) for c in text)


def _number(value: float, signed: bool) -> str:
    # Normalize printed negative zero, but do not make decisions from rounded text.
    shown = f"{value:.2f}"
    if shown == "-0.00":
        shown = "0.00"
    if shown.startswith("-"):
        return r"\ensuremath{-}" + shown[1:]
    if signed and shown != "0.00":
        return r"\ensuremath{+}" + shown
    return shown


@dataclass(frozen=True)
class Estimate:
    value: float | None
    low: float | None = None
    high: float | None = None
    descriptive: bool = False

    def validate(self) -> None:
        if (self.low is None) != (self.high is None):
            raise ValueError("both interval endpoints must be supplied together")
        if self.value is None and (self.low is not None or self.descriptive):
            raise ValueError("cannot pair a missing estimate with an interval or descriptive point")
        if any(not math.isfinite(x) for x in (self.value, self.low, self.high) if x is not None):
            raise ValueError("estimate and endpoints must be finite or explicitly absent")
        if self.low is not None and (self.high < self.low or self.descriptive):
            raise ValueError("invalid interval or interval on descriptive endpoint")

    def latex(self, *, signed: bool = False) -> str:
        self.validate()
        if self.value is None:
            return r"\textemdash{}"
        label = _number(self.value, signed)
        if self.low is not None:
            lo, hi = (_number(x, signed) for x in (self.low, self.high))
            return f"{label} [{lo}, {hi}]"
        if self.descriptive:
            return label + " (d)"
        return label


@dataclass(frozen=True)
class AbsoluteRow:
    panel: str
    decoder: str
    k: int
    mean: Estimate
    worst_quarter: Estimate
    groups: int


@dataclass(frozen=True)
class PairedRow:
    label: str  # Name the reference first, e.g. 'Random vs. family-tail'.
    mean_difference: Estimate
    worst_quarter_difference: Estimate
    groups: int


def _validate_count(value: int, field: str) -> None:
    if not isinstance(value, int) or value < 0:
        raise ValueError(f"invalid {field}: expected a nonnegative integer")


def render_blocked_table(
    levels: Sequence[AbsoluteRow], contrasts: Sequence[PairedRow], output: Path
) -> None:
    """Write a booktabs fragment at normal table type size (9 pt in NeurIPS).

    Provide the input order explicitly. The manuscript caption should define
    the two endpoints, contrast orientation, interval level and resampling,
    and the meaning of the displayed group count. Define (d) as descriptive if
    used. Report absence of intervals separately if uncertainty is unavailable;
    a bare point is not a zero-width CI.
    """
    if not levels or not contrasts:
        raise ValueError("the comparison requires absolute losses and paired differences")
    lines = [
        "% Generated tabular fragment. Requires booktabs. Include under the table caption.",
        r"\begingroup\small",
        r"\begin{tabular}{@{}llrrrr@{}}",
        r"\toprule",
        r"Panel & Decoder & $k$ & Mean MAE & Worst-quarter MAE & Groups \\",
        r"\midrule",
    ]
    for row in levels:
        _validate_count(row.k, "attempted budget")
        _validate_count(row.groups, "groups")
        numeric = (row.mean.value, row.worst_quarter.value)
        if any(x is not None and (x < 0 or not row.groups) for x in numeric):
            raise ValueError("absolute MAE must be nonnegative and have scored groups")
        cells = (_label(row.panel), _label(row.decoder), str(row.k), row.mean.latex(),
                 row.worst_quarter.latex(), str(row.groups))
        lines.append(" & ".join(cells) + r" \\")
    lines += [r"\midrule", r"\multicolumn{6}{@{}l@{}}{\emph{Paired differences (left minus right)}} \\"]
    for row in contrasts:
        _validate_count(row.groups, "paired groups")
        if not row.groups and any(x.value is not None for x in (row.mean_difference, row.worst_quarter_difference)):
            raise ValueError("a paired estimate requires scored paired groups")
        cells = (r"\multicolumn{3}{@{}l}{" + _label(row.label) + "}",
                 row.mean_difference.latex(signed=True), row.worst_quarter_difference.latex(signed=True),
                 str(row.groups))
        lines.append(" & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
