"""Width-aware vector reachability display for fixed board-specific cohorts."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import FixedLocator, PercentFormatter

from reachability import RULES, BoardRow
from vector import icml_style, save_vector, tex_font_size

# Preserve both hue and distinct dashes when rules have close or equal outcomes.
# In overlaps draw the solid line first and retain gaps in both overlaid lines.
STROKES = {
    "mean": ("#234C79", "-", "o", 1.85),
    "median": ("#A74214", (0, (4, 2.6)), "s", 1.55),
    "borda": ("#157057", (0.6, (1, 2.7)), "^", 1.4),
}


def draw_reachability(
    rows: Sequence[BoardRow], caps: Sequence[str], output: Path,
    *, width_in: float, min_font_pt: float, population: str = "Competitive entrants",
) -> None:
    """Render exactly certified K≤k curves (counts/board-specific cohort size).

    `width_in` is the smallest intended placement width, not a raster setting.
    `caps` are ready-to-print titles with units shared across the two boards.
    Hatched areas, if present, give certified bounds for unresolved minima
    while retaining all targets in the denominator. All-task reachability must
    be known independently before rendering.
    """
    if not rows or not caps:
        raise ValueError("empty board or cap dimension")
    if len(caps) > 4 or width_in < 1.85 * len(caps):
        raise ValueError("use fewer cap columns at this figure width")
    has_bounds = False
    for row in rows:
        if len(row.cells) != len(caps):
            raise ValueError(f"{row.name!r} does not supply one cell per cap")
        first = row.cells[0]
        for panel in row.cells:
            if panel.ids != first.ids or panel.m != first.m:
                raise ValueError(f"caps must share task count and target IDs for {row.name!r}")
            for rule in RULES:
                curve = panel.curve(rule)
                if curve.possible[-1] != curve.reach[-1]:
                    raise ValueError(f"{row.name!r}/{rule}: unresolved all-task reachability")
                has_bounds |= curve.possible != curve.reach
    with plt.rc_context(icml_style(min_font_pt)):
        height_in = 0.65 + len(rows) * (1.49 + max(0, min_font_pt - 8) / 10)
        fig = plt.figure(figsize=(width_in, height_in), layout="constrained")
        try:
            fig.get_layout_engine().set(w_pad=0.045, h_pad=0.035, hspace=0.04)
            sections = fig.subfigures(len(rows), 1, squeeze=False, hspace=0.05)
            for ri, row in enumerate(rows):
                section = sections[ri, 0]
                axs = section.subplots(1, len(caps), sharey=True, squeeze=False)[0]
                n = row.cells[0].n
                section.suptitle(f"{row.name} (n = {n})", fontsize=tex_font_size(min_font_pt + 1),
                                 fontweight="bold", x=0.015, ha="left")
                for ci, (cap, panel) in enumerate(zip(caps, row.cells, strict=True)):
                    ax = axs[ci]
                    m = panel.m
                    ax.set_title(cap, loc="left")
                    ax.set_xlim(-0.022 * m, 1.035 * m)
                    ax.set_ylim(-0.04, 1.05)
                    # Make the two reported fixed-budget readings (2 and 15)
                    # easy to locate on the actual grids rather than interpolate.
                    ticks = {6: [0, 2, 4, 6], 57: [0, 15, 30, 45, 57]}.get(m)
                    ax.xaxis.set_major_locator(FixedLocator(ticks or ([0, m // 2, m] if m > 1 else [0, 1])))
                    ax.yaxis.set_major_locator(FixedLocator([0, 0.25, 0.5, 0.75, 1]))
                    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
                    ax.grid(axis="y", color="#D2D2D2", linewidth=0.55)
                    if ci != 0:
                        ax.tick_params(axis="y", length=0)
                    curves = {r: panel.curve(r) for r in RULES}
                    for rule, hatch in zip(RULES, ("///", "\\\\", "xxx"), strict=True):
                        curve = curves[rule]
                        if curve.reach != curve.possible:
                            ax.fill_between(range(m + 1), [c / n for c in curve.reach],
                                            [c / n for c in curve.possible], step="post",
                                            facecolor="none", edgecolor=STROKES[rule][0],
                                            linewidth=0.65, hatch=hatch, zorder=1.5)
                    for rule, curve in curves.items():
                        color, dashes, marker, lw = STROKES[rule]
                        y = [c / n for c in curve.reach]
                        ax.step(range(m + 1), y, where="post", color=color,
                                linestyle=dashes, linewidth=lw)
                        # A last-observation jump at exactly m still has a visible endpoint.
                        ax.plot(m, y[-1], marker=marker, color=color, markersize=3.2,
                                markeredgewidth=0.75, markerfacecolor="none", linestyle="none")
            groups = [
                Line2D([], [], color=STROKES[r][0], linestyle=STROKES[r][1],
                       marker=STROKES[r][2], markersize=4, markerfacecolor="none",
                       linewidth=STROKES[r][3], label=r.capitalize())
                for r in RULES
            ]
            if has_bounds:
                groups.append(Patch(facecolor="none", edgecolor="#333333", hatch="///",
                                    label="Bounds for unresolved minima"))
            fig.legend(handles=groups, loc="outside upper center", ncol=len(groups), frameon=False,
                       handlelength=2.8)
            fig.supxlabel("Task budget, k (task units)", fontsize=tex_font_size(min_font_pt + 1))
            fig.supylabel(f"{population} reaching sole first", fontsize=tex_font_size(min_font_pt + 1))
            save_vector(fig, output, "Sole-first reachability by task budget")
        finally:
            plt.close(fig)
