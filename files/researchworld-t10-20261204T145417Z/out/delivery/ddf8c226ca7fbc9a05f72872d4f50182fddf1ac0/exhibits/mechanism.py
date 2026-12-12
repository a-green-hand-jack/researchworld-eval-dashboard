"""Render clean/dirty contributions to the total paired width difference."""
from dataclasses import dataclass
from math import isclose, isfinite
from pathlib import Path
from typing import Optional, Sequence

import layout
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import MaxNLocator, StrMethodFormatter

from public import Estimate


@dataclass(frozen=True)
class Decomposition:
    label: str
    n: int
    clean_fraction: float
    clean: float  # E[1_clean (W_reference - W_priority)]
    dirty: float  # E[1_dirty (W_reference - W_priority)]
    total: float
    mc: Optional[Estimate]  # None for exact-law averaging, not missing uncertainty

    def __post_init__(self):
        if not (self.label and self.n > 0 and 0 <= self.clean_fraction <= 1
                and all(isfinite(x) for x in (self.clean, self.dirty, self.total))):
            raise ValueError(f"Malformed decomposition: {self}")
        if not isclose(self.total, self.clean + self.dirty, abs_tol=2e-10):
            raise ValueError(f"Clean and dirty contributions do not sum to total: {self}")
        if self.mc is not None and not isclose(self.mc.value, self.total, abs_tol=2e-10):
            raise ValueError(f"Uncertainty reported for a different quantity: {self}")


def _percent(value: float) -> str:
    if value in (0, 1):
        return f"{100 * value:g}%"
    percent = f"{100 * value:.1f}"
    return {"0.0": "<0.1%", "100.0": ">99.9%"}.get(percent, f"{percent}%")


# Distinct fill and texture, in addition to hue.
CLEAN_STYLE = dict(facecolor="#498ab1", edgecolor="#28576d", linewidth=0.5)
DIRTY_STYLE = dict(facecolor="#f2c47f", edgecolor="#8c5b17", linewidth=0.5, hatch="///")


def render(cells: Sequence[Decomposition], output: Path, *, width_in: float,
           min_type_pt: float) -> float:
    if not cells or len({(c.label, c.n) for c in cells}) != len(cells):
        raise ValueError("Need distinct, nonempty mechanism cases")
    y_max = len(cells) - 0.5
    height_in = 1.1 + 0.36 * len(cells)
    with layout.plt.rc_context(layout.STYLE):
        fig = layout.plt.figure(figsize=(width_in, height_in))
        try:
            grid = fig.add_gridspec(1, 3, width_ratios=(1.8, 2.75, 0.61),
                                    left=0.025, right=0.982, top=1 - 0.56 / height_in,
                                    bottom=0.43 / height_in, wspace=0.14)
            labels, effects, clean = grid.subplots(sharey=True)
            axes = (labels, effects, clean)
            for ax, title in zip(axes, ("Fixed synthetic cohort", "Mean width difference", "Clean")):
                ax.set_title(title, loc="left" if ax is labels else "center",
                             fontweight="bold", pad=7)
                ax.set(ylim=(y_max, -0.5), yticks=[])
            for ax in (labels, clean):
                ax.set(xlim=(0, 1), xticks=[])
                ax.spines["bottom"].set_visible(False)

            lo, hi = 0.0, 0.0
            for y, cell in enumerate(cells):
                if y % 2 == 0:
                    for ax in axes:
                        ax.axhspan(y - 0.49, y + 0.49, color="#f2f4f5", linewidth=0, zorder=-2)
                labels.text(0, y, f"{cell.label}\nn = {cell.n:,}", va="center", ha="left",
                            linespacing=0.95)
                clean.text(0.5, y, _percent(cell.clean_fraction), va="center", ha="center")
                negative, positive = 0.0, 0.0
                for value, style in ((100 * cell.clean, CLEAN_STYLE), (100 * cell.dirty, DIRTY_STYLE)):
                    if value:
                        effects.barh(y + 0.13, value, left=negative if value < 0 else positive,
                                     height=0.30, **style)
                    negative += min(value, 0)
                    positive += max(value, 0)
                lo, hi = min(lo, negative), max(hi, positive)
                if cell.mc is None:
                    effects.plot(100 * cell.total, y - 0.22, marker="D", color="#202020", ms=4)
                else:
                    lo, hi = min(lo, 100 * cell.mc.low), max(hi, 100 * cell.mc.high)
                    effects.errorbar(100 * cell.total, y - 0.22,
                                     xerr=[[100 * (cell.total - cell.mc.low)],
                                           [100 * (cell.mc.high - cell.total)]],
                                     fmt="o", color="#202020", ms=3.8, elinewidth=0.8,
                                     capsize=1.6, capthick=0.65, zorder=3)
            effects.axvline(0, color="#555555", linestyle=(0, (3, 2)), linewidth=0.85, zorder=-1)
            gap = max((hi - lo) * 0.05, 0.025)
            effects.set(xlim=(lo - gap, hi + gap), xlabel="Centered exact − priority (pp)")
            effects.xaxis.set_major_locator(MaxNLocator(5))
            effects.xaxis.set_major_formatter(StrMethodFormatter("{x:g}"))
            effects.tick_params(axis="x", pad=1.7)

            markers = []
            if any(c.mc is None for c in cells):
                markers.append(Line2D([], [], marker="D", color="#202020", linestyle="none",
                                      markersize=4, label="Total (exact)"))
            if any(c.mc is not None for c in cells):
                markers.append(Line2D([], [], marker="o", color="#202020", linestyle="-",
                                      markersize=4, label="Total (audits)"))
            handles = [Patch(label="Clean term", **CLEAN_STYLE),
                       Patch(label="Dirty term", **DIRTY_STYLE), *markers]
            legend = fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, 0.995),
                                ncols=len(handles), frameon=False, handlelength=1.15,
                                columnspacing=1.02, handletextpad=0.28)
            fig.canvas.draw()
            if (legend.get_window_extent().width > fig.bbox.width - 6
                    or any(txt.get_window_extent().x1 > effects.bbox.x0 - 2 for txt in labels.texts)):
                raise ValueError("Use shorter scenario labels at the intended placement")
            return layout.save_vector(fig, output, placement_in=width_in, min_type_pt=min_type_pt)
        finally:
            layout.plt.close(fig)
