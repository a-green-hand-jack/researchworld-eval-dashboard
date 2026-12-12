"""LaTeX float helpers for the paper repository's presentation contribution."""

from dataclasses import dataclass
from pathlib import PurePosixPath
import re
from typing import Sequence

from .reachability import tex_escape


_LABEL = re.compile(r"(?:fig|tab):[a-z0-9]+(?:-[a-z0-9]+)*\Z")


def _validate_float(label: str, caption_tex: str, prefix: str):
    if not _LABEL.fullmatch(label) or not label.startswith(prefix + ":"):
        raise ValueError(f"Invalid {prefix!r} LaTeX label: {label!r}")
    if not caption_tex.strip():
        raise ValueError(f"Missing caption for {label!r}")


def figure_float(asset: str, label: str, caption_tex: str) -> str:
    _validate_float(label, caption_tex, "fig")
    p = PurePosixPath(asset)
    if p.is_absolute() or ".." in p.parts or p.suffix != ".pdf" or not re.fullmatch(r"[\w./-]+", asset):
        raise ValueError(f"Unexpected vector asset path: {asset!r}")
    return "\n".join([
        r"\begin{figure}[tbp]", r"\centering", rf"\includegraphics[width=\linewidth]{{{asset}}}",
        rf"\caption{{{caption_tex}}}", rf"\label{{{label}}}", r"\end{figure}", "",
    ])


def table_float(tabular_tex: str, label: str, caption_tex: str) -> str:
    _validate_float(label, caption_tex, "tab")
    if not tabular_tex.strip():
        raise ValueError(f"Missing data for {label!r}")
    return "\n".join([
        r"\begin{table}[tbp]", rf"\caption{{{caption_tex}}}", rf"\label{{{label}}}",
        r"\centering", tabular_tex.rstrip(), r"\end{table}", "",
    ])


@dataclass(frozen=True)
class BoardScope:
    name: str
    release: str
    units: str
    task_count: int
    scale: str
    entrant_unit: str
    roster_count: int
    matched_count: int
    leaders: tuple[int, int, int]  # mean, median, Borda
    source_mean_check: str

    def __post_init__(self):
        if any(not s.strip() for s in (self.name, self.release, self.units, self.scale,
                                        self.entrant_unit, self.source_mean_check)):
            raise ValueError(f"Incomplete scope definitions: {self!r}")
        if not 0 < self.matched_count <= self.roster_count or self.task_count <= 0:
            raise ValueError(f"Invalid population counts: {self!r}")
        if len(self.leaders) != 3 or any(not 1 <= n <= self.roster_count for n in self.leaders):
            raise ValueError(f"Expected nonempty rank-1 sets per rule: {self!r}")


def scope_tabular(boards: Sequence[BoardScope]) -> str:
    if len(boards) != 2 or boards[0].name == boards[1].name:
        raise ValueError("Provide distinct scope definitions for the two boards")
    rows = [
        ("", [s.name for s in boards]),
        ("Snapshot", [s.release for s in boards]),
        ("Task units", [f"{s.task_count} {s.units}" for s in boards]),
        ("Score scale", [s.scale for s in boards]),
        ("Entrant unit", [s.entrant_unit for s in boards]),
        ("Full roster", [str(s.roster_count) for s in boards]),
        ("Matched cohort", [str(s.matched_count) for s in boards]),
        ("Rank 1 by rule", [" / ".join(map(str, s.leaders)) for s in boards]),
        ("Source-mean check", [s.source_mean_check for s in boards]),
    ]
    lines = [r"\begin{tabularx}{\linewidth}{@{}lXX@{}}", r"\toprule"]
    for i, (label, cells) in enumerate(rows):
        text = [tex_escape(label)] + [tex_escape(cell) for cell in cells]
        if i == 0:
            text[1:] = [r"\textbf{" + s + "}" for s in text[1:]]
        lines.append(" & ".join(text) + r" \\")
        if i == 0:
            lines.append(r"\midrule")
    lines.extend([r"\bottomrule", r"\end{tabularx}", ""])
    return "\n".join(lines)
