"""Format full results as booktabs longtables; no analysis is performed here."""
from dataclasses import dataclass
from math import isfinite
from pathlib import Path
import re
from typing import Optional, Sequence

from public import Estimate


LONG_METHOD_NAMES = {
    "priority": "Clean priority (C)",
    "half_priority": "Half priority (C)",
    "centered": "Centered exact (C)",
    "equal_tail": "Equal-tail exact (C)",
    "bonferroni": "Stratum Bonferroni (C)",
    "disagreement": "Disagreement (M)",
    "ppi_raw": "Raw-score PPI (M)",
    "ppi_hard": "Hard-call PPI (M)",
    "gold_only": "Gold only (M)",
    "wald_raw": "Raw-score Wald (A)",
    "wald_raw_tuned": "Tuned raw-score Wald (A)",
    "wald_hard": "Hard-call Wald (A)",
    "wald_hard_tuned": "Tuned hard-call Wald (A)",
}


@dataclass(frozen=True)
class ResultRow:
    method: str
    width: float
    coverage: float
    coverage_mc: Optional[Estimate]
    paired: Optional[float]
    paired_mc: Optional[Estimate]
    zero: float  # count in empirical case, probability in exact-law case
    fallback: float  # count in empirical case, probability in exact-law case

    def __post_init__(self):
        if self.method not in LONG_METHOD_NAMES:
            raise ValueError(f"Unidentified method: {self.method}")
        if not all(0 <= x <= 1 for x in (self.width, self.coverage)):
            raise ValueError(f"Expected width and coverage in proportion units: {self}")
        if (self.paired is None) != (self.method == "priority"):
            raise ValueError(f"Only clean priority has no reference-minus-priority contrast: {self}")
        if self.paired is not None and not isfinite(self.paired):
            raise ValueError(f"Non-finite paired contrast: {self}")
        if self.coverage_mc is not None and not (
                0 <= self.coverage_mc.low <= self.coverage_mc.high <= 1
                and abs(self.coverage_mc.value - self.coverage) < 1e-10):
            raise ValueError(f"MC coverage limits refer to a different estimate: {self}")
        if self.paired_mc is not None and (self.paired is None or
                                          abs(self.paired_mc.value - self.paired) >= 1e-10):
            raise ValueError(f"MC paired limits refer to a different estimate: {self}")


@dataclass(frozen=True)
class ResultCase:
    cohort: str
    M: int
    n: int
    reps: Optional[int]  # only None for an exact probability law
    results: Sequence[ResultRow]

    def __post_init__(self):
        methods = [r.method for r in self.results]
        if (not self.cohort or not (0 < self.n <= self.M) or len(methods) != len(set(methods))
                or "priority" not in methods or (self.reps is not None and self.reps < 1)):
            raise ValueError(f"Malformed results case: {self}")
        for row in self.results:
            amounts = row.zero, row.fallback
            if self.reps is None:
                valid = (row.coverage_mc is None and row.paired_mc is None
                         and all(0 <= x <= 1 for x in amounts))
            else:
                valid = (row.coverage_mc is not None
                         and (row.paired is None or row.paired_mc is not None)
                         and all(0 <= x <= self.reps and x == int(x) for x in amounts))
            if not valid:
                raise ValueError(f"Monte Carlo/exact evidence mismatch: {self.cohort}, {self.n}, {row}")


def escape(text: str) -> str:
    replacements = {"&": r"\&", "%": r"\%", "#": r"\#", "$": r"\$", "_": r"\_",
                    "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}",
                    "^": r"\textasciicircum{}", "\\": r"\textbackslash{}"}
    return "".join(replacements.get(char, char) for char in text)


def number(value: float, digits: int = 2) -> str:
    if round(value, digits) == 0:
        value = 0.0  # No formatted negative zero.
    text = f"{abs(value):.{digits}f}"
    return rf"\({text}\)" if value >= 0 else rf"\(-{text}\)"


def _estimate(value: Optional[float], mc: Optional[Estimate], digits: int) -> str:
    if value is None:
        return r"\textemdash{}"
    summary = number(100 * value, digits)
    if mc is not None:
        summary += f" [{number(100 * mc.low, digits)}, {number(100 * mc.high, digits)}]"
    return summary


def _cases(cases: Sequence[ResultCase]) -> str:
    out = []
    for case in cases:
        qualifier = f"{case.reps:,} audits" if case.reps is not None else "exact audit law"
        line = f"{escape(case.cohort)} ($M={case.M}$, $n={case.n}$; {qualifier})"
        out.append(rf"\multicolumn{{5}}{{@{{}}l}}{{\textbf{{{line}}}}} \\*")
        for i, row in enumerate(case.results):
            amounts = (f"{int(row.zero)} / {int(row.fallback)}" if case.reps is not None
                       else f"{number(100 * row.zero)} / {number(100 * row.fallback)}")
            fields = (LONG_METHOD_NAMES[row.method], _estimate(row.width, None, 3),
                      _estimate(row.coverage, row.coverage_mc, 2),
                      _estimate(row.paired, row.paired_mc, 3), amounts)
            # Keep each budget and all its methods together across page breaks.
            out.append(" & ".join(fields) + (r" \\" if i == len(case.results) - 1 else r" \\*"))
        out.append(r"\addlinespace")
    return "\n".join(out)


def write_results(cases: Sequence[ResultCase], output: Path, *, title: str, label: str) -> None:
    """A complete smaller-font table at intrinsic width; requires booktabs + longtable."""
    if (not cases or not re.fullmatch(r"tab:[a-z0-9-]+", label)
            or len({(c.cohort, c.n) for c in cases}) != len(cases)):
        raise ValueError("Expected distinct cases and a valid table label")
    modes = {c.reps is None for c in cases}
    if len(modes) != 1:
        raise ValueError("Separate Monte Carlo and exact-law cases for clear units")
    exact, = modes
    evidence = ("Probabilities and mean widths use the exact audit law. The last column "
                "gives event probabilities (\\%)." if exact else
                "Brackets are pointwise 95\\% Monte Carlo intervals, paired for the width "
                "difference. The last column gives audit counts.")
    caption = (
        f"{escape(title)}. Mean width and reference-minus-priority width difference "
        "($\\Delta$, positive favors clean priority) are in prevalence percentage points. "
        f"Coverage is shown in percent. {evidence} C: exact conditional on hard-stratum "
        "audit sizes; M: exact marginal; A: asymptotic design analogue. "
        "See the method definitions in the text."
    )
    heading = ["Method", "Width", "Coverage", r"$\Delta$ width", "Zero / fallback"]
    write_block(output, title, label, caption, heading, preformatted=_cases(cases))


def write_block(output: Path, title: str, label: str, caption: str, headers: Sequence[str],
                rows: Sequence[Sequence[str]] = (), *, preformatted: str = "") -> None:
    """Write a breakable TeX table. Caption, headers and values are TeX fragments."""
    k = len(headers)
    if not re.fullmatch(r"tab:[a-z0-9-]+", label) or not k or any(len(row) != k for row in rows):
        raise ValueError(f"Malformed table: {label}")
    if not ((bool(rows) or bool(preformatted)) and not (rows and preformatted)):
        raise ValueError(f"Supply rows or preformatted content for {label}")
    body = preformatted or "\n".join(" & ".join(row) + r" \\" for row in rows)
    head = "\n".join((r"\toprule", " & ".join(headers) + r" \\", r"\midrule"))
    align = "@{}l" + "r" * (k - 1) + "@{}"
    tex = (
        "% Generated by the exhibit generator; no manual table cells.\n"
        "\\begingroup\n\\small\n\\setlength{\\tabcolsep}{3pt}\n"
        "\\setlength{\\LTcapwidth}{\\linewidth}\n"
        f"\\begin{{longtable}}{{{align}}}\n"
        f"\\caption[{escape(title)}]{{{caption}}}\\label{{{label}}} \\\\\n{head}\n\\endfirsthead\n"
        f"\\multicolumn{{{k}}}{{@{{}}l}}{{\\tablename~\\thetable{{}} (continued)}} \\\\\n{head}\n"
        f"\\endhead\n\\midrule\n\\multicolumn{{{k}}}{{r@{{}}}}{{Continues on the next page}} \\\\\n"
        "\\endfoot\n\\bottomrule\n\\endlastfoot\n"
        f"{body}\n\\end{{longtable}}\n\\endgroup\n"
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(tex, encoding="utf-8")
