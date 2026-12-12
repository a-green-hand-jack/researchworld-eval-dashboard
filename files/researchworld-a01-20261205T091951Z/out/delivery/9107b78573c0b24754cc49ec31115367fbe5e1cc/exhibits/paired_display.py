"""Layout for the paired lead exhibit, independent of analysis file/schema.

Accepts *adjudicated* joint counts. It does not pick an endpoint, infer ties,
classify frontiers, or construct counts from the source score table. The final
adapter will select one analysis run and verified target/cohort definitions.
"""

from dataclasses import dataclass
from pathlib import Path

import matplotlib as mpl
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.colors import to_rgb
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle

TEXT = "#24282e"
MEAN = "#275e92"
MEDIAN = "#ad5509"
CATEGORIES = (
    ("mean_advantage", "Mean advantage only*"),
    ("median_advantage", "Median advantage only*"),
    ("reversal", "Direction reverses"),
    ("equal", "Equal, nonempty"),
    ("both_empty", "Both unattainable"),
    ("unknown", "Unresolved"),
)


@dataclass(frozen=True)
class CutCounts:
    both: int
    mean_only: int
    median_only: int
    neither: int
    unknown: int


@dataclass(frozen=True)
class PanelCounts:
    label: str  # short display label, e.g. benchmark and number of tasks
    k_cuts: tuple[int, ...]
    c_cuts_pp: tuple[int, ...]
    # Near-top counts for the margin-qualified endpoint at each (k, c).
    cuts: dict[tuple[int, int], CutCounts]
    eligible: int
    n_full: int
    n_near_top: int
    frontier_full: dict[str, int]
    frontier_near_top: dict[str, int]


def _positive_sorted(values: tuple[int, ...]) -> bool:
    return bool(values) and all(type(v) is int and v > 0 for v in values) and tuple(sorted(set(values))) == values


def _count_sum(values, n: int) -> bool:
    nums = tuple(values)
    return all(type(v) is int and v >= 0 for v in nums) and sum(nums) == n


def validate_panel(panel: PanelCounts) -> None:
    if not (panel.eligible >= panel.n_full >= panel.n_near_top >= 0):
        raise ValueError(f"{panel.label}: need eligible ≥ full ≥ near-top ≥ 0")
    if not _positive_sorted(panel.k_cuts) or not _positive_sorted(panel.c_cuts_pp):
        raise ValueError(f"{panel.label}: cuts must be positive, sorted and distinct")
    if set(panel.cuts) != {(k, c) for k in panel.k_cuts for c in panel.c_cuts_pp}:
        raise ValueError(f"{panel.label}: wrong joint count grid")
    names = {key for key, _ in CATEGORIES}
    for counts, n in [(panel.frontier_full, panel.n_full), (panel.frontier_near_top, panel.n_near_top)]:
        if set(counts) != names or not _count_sum(counts.values(), n):
            raise ValueError(f"{panel.label}: incomplete or invalid frontier counts for n={n}")
    for key in names:
        if panel.frontier_near_top[key] > panel.frontier_full[key]:
            raise ValueError(f"{panel.label}: near-top frontier count exceeds full count for {key}")
    for (k, c), counts in panel.cuts.items():
        if not _count_sum(vars(counts).values(), panel.n_near_top):
            raise ValueError(f"{panel.label}: joint counts at k={k}, c={c} pp do not sum to n")


def _wash(color: str, fraction: float):
    """Tint any nonzero count, with saturation increasing with its share."""
    color_rgb = np.array(to_rgb(color))
    t = 0.13 + 0.35 * fraction if fraction else 0
    return (1 - t) + t * color_rgb


def _grid(ax, panel: PanelCounts, show_c_axis: bool):
    ks, cs = panel.k_cuts, panel.c_cuts_pp
    for ix, width in enumerate(ks):
        for iy, depth in enumerate(cs):
            counts = panel.cuts[width, depth]
            for y, number, color in ((iy, counts.mean_only, MEAN), (iy - 0.5, counts.median_only, MEDIAN)):
                share = number / panel.n_near_top if panel.n_near_top else 0
                ax.add_patch(Rectangle((ix - 0.5, y), 1, 0.5, facecolor=_wash(color, share), edgecolor="none"))
                ax.text(ix, y + 0.25, str(number) if panel.n_near_top else "–", color=TEXT, ha="center", va="center")
            if counts.unknown:
                # Border dash flags a missing paired decision without shrinking
                # text or obscuring the observed directional counts.
                ax.add_patch(Rectangle((ix - 0.46, iy - 0.46), 0.92, 0.92, facecolor="none", edgecolor=TEXT,
                                       linestyle=(0, (2, 2)), linewidth=0.7))
    ax.set(xlim=(-0.5, len(ks) - 0.5), ylim=(-0.5, len(cs) - 0.5),
           xticks=np.arange(len(ks)), xticklabels=ks, yticks=np.arange(len(cs)), yticklabels=cs)
    ax.set_xticks(np.arange(len(ks) - 1) + 0.5, minor=True)
    ax.set_yticks(np.arange(len(cs) - 1) + 0.5, minor=True)
    ax.grid(which="minor", lw=0.55, color="#bac0c6")
    ax.tick_params(which="both", length=0, labelleft=show_c_axis, pad=3)
    for spine in ax.spines.values():
        spine.set_color("#929aa2")
        spine.set_linewidth(0.65)


def _count_matrix(ax, panels: tuple[PanelCounts, PanelCounts]):
    ax.set(xlim=(0, 1), ylim=(0, 1))
    ax.axis("off")
    x_left, x_centers = 0, ((0.44, 0.59), (0.77, 0.92))
    ax.text(x_left, 0.90, "Exact frontier class", fontweight="bold", va="center")
    for panel, (xf, xn) in zip(panels, x_centers, strict=True):
        ax.text((xf + xn) / 2, 0.90, panel.label.split(" (")[0], ha="center", va="center", fontweight="bold")
        ax.text(xf, 0.765, f"Full\n(n={panel.n_full:,})", ha="center", va="center", linespacing=1.05)
        ax.text(xn, 0.765, f"Near-top\n(n={panel.n_near_top:,})", ha="center", va="center", linespacing=1.05)
    ax.plot([0, 1], [0.65, 0.65], color="#aeb8c3", lw=0.6)
    for iy, (key, heading) in enumerate(CATEGORIES):
        y = 0.58 - 0.102 * iy
        ax.text(x_left, y, heading, va="center")
        for panel, (xf, xn) in zip(panels, x_centers, strict=True):
            for x, counts in ((xf, panel.frontier_full), (xn, panel.frontier_near_top)):
                ax.text(x, y, f"{counts[key]:,}", ha="center", va="center")


def plot_paired(panels: tuple[PanelCounts, PanelCounts], out: Path, *, width_in: float = 5.5, font_pt: float = 9.5) -> None:
    """Write a full-width vector lead exhibit for two panels, at placed dimensions."""
    if len(panels) != 2:
        raise ValueError("lead exhibit requires exactly two primary panels")
    for panel in panels:
        validate_panel(panel)
    if panels[0].c_cuts_pp != panels[1].c_cuts_pp:
        raise ValueError("cannot share the y-axis across different cap cuts")
    has_unknown = any(row.unknown for panel in panels for row in panel.cuts.values())
    with mpl.rc_context({"font.family": "DejaVu Sans", "font.size": font_pt, "text.color": TEXT,
                         "xtick.color": TEXT, "ytick.color": TEXT, "pdf.fonttype": 42,
                         "savefig.bbox": None}):
        figure = Figure(figsize=(width_in, 4.05))
        FigureCanvasAgg(figure)
        for i, panel in enumerate(panels):
            x = (0.125, 0.565)[i]
            figure.text(x + 0.2, 0.906, f"{panel.label}\nNear-top n={panel.n_near_top:,}",
                        ha="center", va="center", fontweight="bold", linespacing=1.04)
            ax = figure.add_axes((x, 0.565, 0.40, 0.29))
            _grid(ax, panel, show_c_axis=i == 0)
        figure.text(0.035, 0.71, "Per-task cap (score pp)", rotation=90, ha="center", va="center")
        figure.text(0.545, 0.497, "Maximum tasks improved", ha="center", va="center")
        figure.text(0.02, 0.965, "Only one rule wins at the cut", fontweight="bold", va="center")
        figure.text(0.98, 0.965, "Upper: mean only  /  lower: median only", ha="right", va="center")
        if has_unknown:
            figure.text(0.545, 0.457, "Dashed cell: incomplete paired outcomes", ha="center", va="center")
        _count_matrix(figure.add_axes((0.025, 0.061, 0.95, 0.35)), panels)
        figure.text(0.025, 0.035, "*Some budgets favor this rule; none favor the other.", va="center")
        out.parent.mkdir(parents=True, exist_ok=True)
        figure.savefig(out, format="pdf", metadata={"CreationDate": None, "ModDate": None})
