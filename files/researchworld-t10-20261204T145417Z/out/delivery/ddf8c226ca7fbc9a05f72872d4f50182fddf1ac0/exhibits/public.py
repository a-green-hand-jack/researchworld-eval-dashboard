"""Draw paired public-cohort evidence without computing any result intervals."""
from dataclasses import dataclass
from math import isfinite
from pathlib import Path
from typing import Mapping, Sequence

import layout
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator, StrMethodFormatter
from matplotlib.transforms import blended_transform_factory


@dataclass(frozen=True)
class Estimate:
    value: float
    low: float
    high: float

    def __post_init__(self):
        if not (all(map(isfinite, (self.low, self.value, self.high)))
                and self.low <= self.value <= self.high):
            raise ValueError(f"Malformed estimate: {self}")


@dataclass(frozen=True)
class AuditCell:
    cohort: str  # reader-facing finite cohort name, not a code or a domain-level claim
    M: int
    n: int
    repeats: int
    clean_count: int
    coverage: Mapping[str, Estimate]  # proportion [0, 1]; intervals from analysis
    savings: Mapping[str, Estimate]  # ref. mean width minus priority mean width

    def __post_init__(self):
        if not (self.cohort and 0 < self.n <= self.M and 0 <= self.clean_count <= self.repeats
                and self.repeats > 0):
            raise ValueError(f"Malformed public cohort cell: {self}")
        if not all(0 <= x.low <= x.high <= 1 for x in self.coverage.values()):
            raise ValueError(f"Coverage and its MC intervals must be proportions: {self.cohort}")


@dataclass(frozen=True)
class Style:
    label: str
    color: str
    marker: str


# IDs in the presentation view (the analysis adapter maps its own method IDs).
STYLES = {
    "priority": Style("Clean priority", "#191919", "D"),
    "centered": Style("Centered exact", "#0072B2", "o"),
    "disagreement": Style("Disagreement", "#A04400", "s"),
    "ppi": Style("Raw-score PPI", "#007956", "^"),
}
COMPARATORS = tuple(name for name in STYLES if name != "priority")


def percent_count(count: int, total: int) -> str:
    if total == 0:
        return "—"
    if count in {0, total}:
        return f"{round(100 * count / total)}%"
    text = f"{100 * count / total:.1f}"
    if text == "0.0":
        return "<0.1%"
    if text == "100.0":
        return ">99.9%"
    return f"{text}%"


def _point(ax, estimate: Estimate, row: float, method: str) -> None:
    style = STYLES[method]
    ax.errorbar(100 * estimate.value, row,
                xerr=[[100 * (estimate.value - estimate.low)],
                      [100 * (estimate.high - estimate.value)]],
                fmt=style.marker, ms=3.5, color=style.color, mec=style.color,
                elinewidth=0.8, capsize=1.35, capthick=0.65, zorder=3)


def render(cells: Sequence[AuditCell], output: Path, *, width_in: float, min_type_pt: float) -> float:
    """Each row is a budget; groups retain first appearance order of cohorts."""
    if not cells:
        raise ValueError("No public audit results supplied")
    grouped = {}
    for cell in cells:
        if set(STYLES) - cell.coverage.keys() or set(COMPARATORS) - cell.savings.keys():
            raise ValueError(f"Missing main comparison estimates: {cell.cohort}, n={cell.n}")
        grouped.setdefault((cell.cohort, cell.M), []).append(cell)
    if len({name for name, _ in grouped}) != len(grouped):
        raise ValueError("Conflicting sizes for one named cohort")
    if any(len({c.n for c in group}) != len(group) for group in grouped.values()):
        raise ValueError("Duplicate audit budget in public cases")

    header_rows, point_rows, cohort_spans = [], [], []
    y = 0
    for (name, size), group in grouped.items():
        header_rows.append((y - 0.12, f"{name} (M = {size:,})"))
        start = y + 0.55
        for cell in sorted(group, key=lambda c: c.n):
            y += 1
            point_rows.append((y, cell))
        cohort_spans.append((start, y + 0.47))
        y += 1.05

    height_in = 0.85 + 0.31 * (y + 0.20)
    with layout.plt.rc_context(layout.STYLE):
        fig = layout.plt.figure(figsize=(width_in, height_in))
        try:
            grid = fig.add_gridspec(1, 5, width_ratios=(0.52, 1.17, 1.30, 1.25, 0.52),
                                    left=0.027, right=0.984,
                                    top=1 - 0.55 / height_in, bottom=0.44 / height_in, wspace=0.22)
            labels, centered, marginal, coverage, clean = grid.subplots(sharey=True)
            axes = (labels, centered, marginal, coverage, clean)
            for ax, title in zip(axes, ("Audit n", "Centered exact", "Marginal refs.", "Coverage", "Clean")):
                ax.set_title(title, loc="center", fontweight="bold", pad=8)
                ax.set(ylim=(point_rows[-1][0] + 0.59, -0.60), yticks=[])
            for ax in (labels, clean):
                ax.set(xlim=(0, 1), xticks=[])
                ax.spines["bottom"].set_visible(False)
            for row, text in header_rows:
                transform = blended_transform_factory(fig.transFigure, labels.transData)
                fig.text(0.028, row, text, transform=transform,
                         va="center", ha="left", fontweight="bold")
            for i, (row, cell) in enumerate(point_rows):
                if i % 2 == 0:
                    for ax in axes:
                        ax.axhspan(row - 0.46, row + 0.46, color="#f2f4f5", linewidth=0, zorder=-2)
                labels.text(0.5, row, f"{cell.n:,}", va="center", ha="center")
                clean.text(0.5, row, percent_count(cell.clean_count, cell.repeats),
                           va="center", ha="center")
                _point(centered, cell.savings["centered"], row, "centered")
                for method, offset in (("disagreement", -0.16), ("ppi", 0.16)):
                    _point(marginal, cell.savings[method], row + offset, method)
                for method, offset in zip(STYLES, (-0.33, -0.11, 0.11, 0.33)):
                    _point(coverage, cell.coverage[method], row + offset, method)

            for ax, methods in ((centered, ("centered",)), (marginal, ("disagreement", "ppi"))):
                lo = min(0, *(100 * c.savings[m].low for c in cells for m in methods))
                hi = max(0, *(100 * c.savings[m].high for c in cells for m in methods))
                gap = max(0.08 * (hi - lo), 0.025)
                ax.set(xlim=(lo - gap, hi + gap))
            fig.text((centered.get_position().x0 + marginal.get_position().x1) / 2,
                     0.055 / height_in, "Reference − priority (pp); separate scales",
                     ha="center", va="bottom")
            min_cov = min(94.0, *(100 * c.coverage[m].low for c in cells for m in STYLES))
            coverage.set(xlim=(min_cov - 0.25, 100.5), xlabel="Percent")
            for ax, ref, ticks in ((centered, 0.0, 3), (marginal, 0.0, 3), (coverage, 95.0, 3)):
                for start, end in cohort_spans:
                    ax.vlines(ref, start, end, color="#555555", linewidth=0.85,
                              linestyle=(0, (3, 2)), zorder=-1)
                ax.xaxis.set_major_locator(MaxNLocator(ticks))
                ax.xaxis.set_major_formatter(StrMethodFormatter("{x:g}"))
                ax.tick_params(axis="x", pad=1.7)

            handles = [Line2D([], [], color=s.color, marker=s.marker, markersize=4.2,
                              linestyle="none", label=s.label) for s in STYLES.values()]
            legend = fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, 0.993),
                                ncols=len(handles), frameon=False, handlelength=0.85,
                                handletextpad=0.25, columnspacing=0.9)
            fig.canvas.draw()
            if legend.get_window_extent().width > fig.bbox.width - 6:
                raise ValueError("Legend too wide at intended figure placement")
            return layout.save_vector(fig, output, placement_in=width_in, min_type_pt=min_type_pt)
        finally:
            layout.plt.close(fig)
