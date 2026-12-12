"""Render measured request spend as a natural-type, access-grouped TeX table."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import groupby
from math import isfinite
from pathlib import Path
from typing import Literal, Sequence


@dataclass(frozen=True)
class SpendRow:
    access: Literal["score API", "tree internals"]
    method: str
    timed_requests: int
    score_rows: tuple[int, int] | None
    api_calls: tuple[int, int] | None
    wall_p50_ms: float
    wall_p95_ms: float
    cpu_ms: float

    def __post_init__(self) -> None:
        if self.access not in ("score API", "tree internals") or not self.method or self.timed_requests <= 0:
            raise ValueError("timing requires an access regime, method and measured requests")
        if not all(isfinite(v) and v >= 0 for v in (self.wall_p50_ms, self.wall_p95_ms, self.cpu_ms)):
            raise ValueError("request times in milliseconds must be finite and nonnegative")
        if self.wall_p50_ms > self.wall_p95_ms:
            raise ValueError("wall p50 cannot exceed p95")
        for bounds in (self.score_rows, self.api_calls):
            if bounds is not None and not 0 <= bounds[0] <= bounds[1]:
                raise ValueError("invalid observed physical count range")
        if self.access == "score API" and self.score_rows is None:
            raise ValueError("score-API methods need an observed physical row range")


_ESCAPE = {"&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}",
           "~": r"\textasciitilde{}", "^": r"\textasciicircum{}", "\\": r"\textbackslash{}"}


def _tex(text: str) -> str:
    return "".join(_ESCAPE.get(char, char) for char in text)


def _counts(bounds: tuple[int, int] | None) -> str:
    if bounds is None:
        return "--"
    lo, hi = bounds
    return f"{lo:,d}" if lo == hi else f"{lo:,d}--{hi:,d}"


def _ms(value: float) -> str:
    return r"$<0.01$" if 0 < value < 0.01 else f"{value:.2f}"


def _within_cap(row: SpendRow, cap: int) -> str:
    if row.access != "score API":
        return "n/a"
    lo, hi = row.score_rows
    return "Yes" if hi <= cap else "No" if lo > cap else "Varies"


def spend_tabular(rows: Sequence[SpendRow], *, row_cap: int, cpu_stat: Literal["p50", "mean"]) -> str:
    """TeX tabular* only. A caption must specify the timing frame and exclusions."""
    if row_cap <= 0 or cpu_stat not in ("p50", "mean"):
        raise ValueError("supply a positive cap and specify the recorded CPU statistic")
    if not rows or len({(row.access, row.method) for row in rows}) != len(rows):
        raise ValueError("supply nonempty, distinct timed options")
    groups = [(access, list(group)) for access, group in groupby(rows, key=lambda row: row.access)]
    if len({access for access, _ in groups}) != len(groups):
        raise ValueError("timed access regimes must occupy contiguous groups")
    headers = ["Option", r"\shortstack[r]{Timed\\requests}", r"\shortstack[r]{Scored\\rows}",
               r"\shortstack[r]{API\\calls}", r"\shortstack[r]{Wall ms\\p50}", r"\shortstack[r]{Wall ms\\p95}",
               rf"\shortstack[r]{{CPU ms\\{cpu_stat}}}", r"\shortstack[r]{Under\\row cap?}"]
    lines = [r"\begingroup", r"\setlength{\tabcolsep}{3pt}",
             r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}lrrrrrrr@{}}", r"\toprule",
             " & ".join(headers) + r" \\", r"\midrule"]
    for i, (access, group) in enumerate(groups):
        if i:
            lines.append(r"\addlinespace")
        lines.append(rf"\multicolumn{{8}}{{@{{}}l}}{{\emph{{{_tex(access)}}}}} \\")
        for row in group:
            cells = (_tex(row.method), f"{row.timed_requests:,d}", _counts(row.score_rows), _counts(row.api_calls),
                     _ms(row.wall_p50_ms), _ms(row.wall_p95_ms), _ms(row.cpu_ms), _within_cap(row, row_cap))
            lines.append(" & ".join(cells) + r" \\")
    lines.extend((r"\bottomrule", r"\end{tabular*}", r"\endgroup"))
    return "\n".join(lines) + "\n"


def write_spend(rows: Sequence[SpendRow], output: Path, *, row_cap: int, cpu_stat: Literal["p50", "mean"],
                caption_tex: str) -> None:
    """Write the complete manuscript include from timings and a reviewed caption."""
    if output.suffix != ".tex" or not caption_tex.strip():
        raise ValueError("spend output must be a TeX file with a scope-specific caption")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        "\\providecommand{\\DisplaySpendPlacement}{t}\n"
        "\\edef\\DisplayStartTable{\\noexpand\\begin{table}[\\DisplaySpendPlacement]}\n"
        "\\DisplayStartTable\n\\centering\n"
        + "\\caption{" + caption_tex + "}\n\\label{tab:spend}\n"
        + spend_tabular(rows, row_cap=row_cap, cpu_stat=cpu_stat)
        + "\\end{table}\n",
        encoding="utf-8",
    )
