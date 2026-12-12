"""Vector reachability display. Input panels come from certified analysis cases."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

import matplotlib as mpl
from matplotlib.backends.backend_pdf import FigureCanvasPdf
from matplotlib.figure import Figure
from matplotlib.lines import Line2D

from .evidence import RULE_NAMES, RULES, Panel, reachability


POINTS_PER_INCH = 72  # PDF/PostScript points, not TeX's 72.27 pt/in.


@dataclass(frozen=True)
class BoardPanels:
    name: str
    task_unit_plural: str
    # The adapter defines exact cap labels and native units. For this display
    # each column must be a common fixed additive point cap across boards.
    panels: Mapping[str, Panel]


@dataclass(frozen=True)
class PlacedStyle:
    width_bp: float
    font_bp: float
    family: str = "DejaVu Sans"


STROKES = {
    "mean": dict(color="#14649a", linestyle="solid"),
    "median": dict(color="#a63808", linestyle=(0, (4, 2))),
    "borda": dict(color="#137259", linestyle=(0, (1, 1.6))),
}


def _ticks(m: int) -> list[int]:
    if m <= 6:
        return list(range(m + 1))
    interval = next((s for s in (2, 5, 10, 20, 25, 50) if m / s <= 4.5), (m + 3) // 4)
    mid = [k for k in range(interval, m, interval) if m - k >= interval * 0.65]
    return [0, *mid, m]


def _validate(boards: Sequence[BoardPanels], cap_keys: Sequence[str]) -> None:
    if len(boards) != 2 or len(cap_keys) != 3 or len(set(cap_keys)) != 3:
        raise ValueError("The full-width layout needs exactly two boards and three distinct cap columns")
    if boards[0].name == boards[1].name:
        raise ValueError("Board labels must be distinct")
    for board in boards:
        try:
            first = board.panels[cap_keys[0]]
            for cap in cap_keys:
                panel = board.panels[cap]
                if panel.task_count != first.task_count or set(panel.entrants) != set(first.entrants):
                    raise ValueError(f"{board.name}, {cap}: task count or matched cohort changed")
                panel.require_exact()
        except (KeyError, ValueError) as exc:
            raise ValueError(f"Cannot draw exact reachability for {board.name}: {exc}") from exc


def render(
    boards: Sequence[BoardPanels], cap_keys: Sequence[str], style: PlacedStyle, output: Path
) -> None:
    """Draw each K≤k cumulative curve with the entire matched cohort as denominator.

    cap_keys are ordered, already formatted point values (e.g. '2', not
    '0.02' for a two-point cap). This function writes only the figure asset.
    """
    _validate(boards, cap_keys)
    w, f = style.width_bp, style.font_bp
    if f <= 0 or w / f < 38:
        raise ValueError("Placed width too narrow for six readable panels at the requested type size")
    h = 25.3 * f + 36
    left, right, gutter = 5.1 * f, 1.0 * f, 1.45 * f
    cell_w = (w - left - right - 2 * gutter) / 3
    cell_h = 6.8 * f + 2
    top = h - 7.2 * f
    row_gap = 4.4 * f
    color = "#222222"

    with mpl.rc_context({
        "font.family": style.family,
        "font.size": f,
        "axes.labelsize": f,
        "xtick.labelsize": f,
        "ytick.labelsize": f,
        "legend.fontsize": f,
        "text.color": color,
        "axes.labelcolor": color,
        "xtick.color": color,
        "ytick.color": color,
        "pdf.fonttype": 42,
        "pdf.use14corefonts": False,
        "lines.dash_capstyle": "butt",
        "text.usetex": False,
    }):
        fig = Figure(figsize=(w / POINTS_PER_INCH, h / POINTS_PER_INCH), facecolor="white")
        FigureCanvasPdf(fig)
        handles = [Line2D([0], [0], lw=1.6, label=RULE_NAMES[r], **STROKES[r]) for r in RULES]
        fig.legend(
            handles=handles, loc="upper center", bbox_to_anchor=(0.5, 1 - 0.18 * f / h),
            ncols=3, frameon=False, handlelength=2.75, columnspacing=1.25, borderaxespad=0,
        )

        for row, board in enumerate(boards):
            y_top = top - row * (cell_h + row_gap)
            y_low = y_top - cell_h
            first = board.panels[cap_keys[0]]
            header_y = y_top + (3.4 if row == 0 else 1.18) * f
            fig.text(
                left / w, header_y / h,
                f"{board.name}  |  {first.size:,} entrants, {first.task_count} {board.task_unit_plural}",
                va="bottom", weight="bold",
            )
            for column, cap in enumerate(cap_keys):
                x = left + (cell_w + gutter) * column
                ax = fig.add_axes([x / w, y_low / h, cell_w / w, cell_h / h])
                if row == 0:
                    ax.set_title(f"{cap}-point cap", fontsize=f, pad=0.74 * f)
                panel = board.panels[cap]
                m = panel.task_count
                pad = max(m * 0.025, 0.12)
                ax.set(xlim=(-pad, m + pad), ylim=(0, 100), xticks=_ticks(m), yticks=[0, 25, 50, 75, 100])
                ax.tick_params(length=2, width=0.6, pad=2.5, labelleft=column == 0, left=column == 0)
                ax.set_axisbelow(True)
                ax.grid(axis="y", color="#dfdfdf", lw=0.55)
                ax.axvline(m, color="#9b9b9b", lw=0.55, zorder=1)
                for spine in ("right", "top"):
                    ax.spines[spine].set_visible(False)
                for spine in ("left", "bottom"):
                    ax.spines[spine].set(color="#777777", linewidth=0.65, zorder=2)

                for i, rule in enumerate(RULES):
                    counts = reachability(panel, rule)
                    if counts.size != panel.size or counts.unresolved:
                        raise ValueError(f"Inconsistent exact denominator: {board.name}, {cap}, {rule}")
                    percents = [100 * n / panel.size for n in counts.reached]
                    # Extend by only the small plotting pad at the right so a
                    # jump exactly at k=m (including from zero) is visible.
                    x_curve = [*range(m + 1), m + pad]
                    ax.step(
                        x_curve, [*percents, percents[-1]], where="post",
                        linewidth=1.6, clip_on=False, zorder=3 + i, **STROKES[rule],
                    )

        y_center = (top + (top - 2 * cell_h - row_gap)) / 2
        fig.text(0.9 * f / w, y_center / h, "Able to become sole first (%)",
                 rotation=90, va="center", ha="center")
        fig.text((left + (w - left - right) / 2) / w, 0.46 * f / h,
                 "Task budget (count)", ha="center", va="bottom")
        output.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output, format="pdf", metadata={"CreationDate": None, "ModDate": None})
