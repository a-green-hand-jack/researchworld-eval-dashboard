"""Small LaTeX table bodies; floats, captions and labels belong to the manuscript."""

from collections.abc import Sequence
from pathlib import Path

from display import Estimate, format_value, tex_escape


def count(value: int | None) -> str:
    if value is None:
        return r"\textemdash{}"
    if isinstance(value, bool) or int(value) != value or value < 0:
        raise ValueError(f"not a nonnegative integral count: {value}")
    return f"{int(value):,}"


def estimate(e: Estimate, *, unit="native", places: int = 2, signed: bool = False) -> str:
    def f(x):
        return format_value(x, unit=unit, places=places, tex=True, signed=signed)

    if (e.low is None) != (e.high is None):
        raise ValueError("one-sided bounds require separate labeled columns")
    if e.low is None:
        return f(e.point)
    return f"{f(e.point)} [{f(e.low)}, {f(e.high)}]"


def tabular(destination: Path, column_spec: str, headings: Sequence[str],
            rows: Sequence[Sequence[str]], *, comment: str) -> None:
    """Write a booktabs fragment from already escaped/LaTeX-formatted cells."""
    if not rows or not headings or any(len(r) != len(headings) for r in rows):
        raise ValueError("expected nonempty rectangular table cells")
    if "\n" in comment or any("\n" in x for r in [headings, *rows] for x in r):
        raise ValueError("no multiline LaTeX source in cells or provenance comment")
    end = r" \\"
    lines = [
        "% Generated; do not edit. " + comment,
        rf"\begin{{tabular}}{{{column_spec}}}",
        r"\toprule", " & ".join(headings) + end, r"\midrule",
        *(" & ".join(row) + end for row in rows),
        r"\bottomrule", r"\end{tabular}", "",
    ]
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text("\n".join(lines), encoding="utf-8")


__all__ = ["count", "estimate", "tabular", "tex_escape"]
