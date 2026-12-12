"""Typeset predeclared fixed-budget anchors without changing paired outcomes."""

from dataclasses import dataclass
from pathlib import Path

from paired_display import CutCounts


def anchor_keys(tasks: int) -> tuple[tuple[int, int], ...]:
    """(k, score pp) reporting cuts: one task, one-quarter, one-half."""
    if tasks < 1:
        raise ValueError("an anchor panel must have at least one task")
    return (1, 20), ((tasks + 3) // 4, 5), ((tasks + 1) // 2, 10)


@dataclass(frozen=True)
class AnchorPanel:
    name_tex: str  # controlled benchmark label, not a source-provided raw string
    eligible: int
    tasks: int
    n_full: int
    n_near_top: int
    full: dict[tuple[int, int], tuple[CutCounts, CutCounts]]  # margin, then sole first
    near_top: dict[tuple[int, int], tuple[CutCounts, CutCounts]]


def validate_panel(panel: AnchorPanel) -> None:
    if not 0 <= panel.n_near_top <= panel.n_full <= panel.eligible:
        raise ValueError(f"{panel.name_tex}: incoherent denominators")
    for n, anchors in ((panel.n_full, panel.full), (panel.n_near_top, panel.near_top)):
        if set(anchors) != set(anchor_keys(panel.tasks)):
            raise ValueError(f"{panel.name_tex}: missing/unexpected fixed-budget anchors")
        for cut, outcomes in anchors.items():
            if len(outcomes) != 2:
                raise ValueError(f"expected both margin and sole-first outcomes at {cut}")
            for counts in outcomes:
                vals = vars(counts).values()
                if not all(type(v) is int and v >= 0 for v in vals) or sum(vals) != n:
                    raise ValueError(f"{panel.name_tex}: invalid anchor counts at {cut} for n={n}")
    for cut in panel.full:
        for full, top in zip(panel.full[cut], panel.near_top[cut], strict=True):
            if any(vars(top)[key] > value for key, value in vars(full).items()):
                raise ValueError(f"{panel.name_tex}: a near-top count exceeds its full count at {cut}")


def write_budget_anchors(panels: tuple[AnchorPanel, ...], out: Path) -> None:
    if not panels:
        raise ValueError("need a panel for the budget table")
    row_end = r" \\"
    rows = [
        r"% Requires booktabs. Center in the 5.5-in text block; do not resize.",
        r"\begingroup",
        r"\small",
        r"\setlength{\tabcolsep}{3pt}",
        r"\begin{tabular}{@{}rr@{\hspace{9pt}}rrrrr@{\hspace{9pt}}rrrrr@{}}",
        r"\toprule",
        r"& & \multicolumn{5}{c}{Margin-qualified first} & \multicolumn{5}{c}{Sole first}" + row_end,
        r"\cmidrule(lr){3-7}\cmidrule(l){8-12}",
        r"$k$ & $c$ (pp) & Both & Mean & Median & Neither & U & Both & Mean & Median & Neither & U" + row_end,
    ]
    for panel in panels:
        validate_panel(panel)
        rows.extend((r"\midrule", rf"\multicolumn{{12}}{{@{{}}l}}{{\textbf{{{panel.name_tex}}}: "
                      rf"{panel.tasks} tasks, {panel.eligible:,} eligible configurations}}" + row_end))
        for name, n, anchors in (("Full", panel.n_full, panel.full), ("Near-top", panel.n_near_top, panel.near_top)):
            rows.append(rf"\multicolumn{{12}}{{@{{}}l}}{{{name} paired targets ($n={n:,}$)}}" + row_end)
            for k, cap in anchor_keys(panel.tasks):
                values = [k, cap]
                for counts in anchors[k, cap]:
                    values.extend((counts.both, counts.mean_only, counts.median_only, counts.neither, counts.unknown))
                rows.append(" & ".join(f"{val:,}" for val in values) + row_end)
    rows.extend((r"\bottomrule", r"\end{tabular}%", r"\endgroup", ""))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(rows), encoding="utf-8")
