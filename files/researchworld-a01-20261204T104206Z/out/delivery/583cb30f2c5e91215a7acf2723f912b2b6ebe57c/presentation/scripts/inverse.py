"""Visualize per-entrant direction flags on the exact inverse cap domains."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

import matplotlib as mpl
from matplotlib.backends.backend_pdf import FigureCanvasPdf
from matplotlib.figure import Figure
from matplotlib.patches import Patch

from .reachability import POINTS_PER_INCH, PlacedStyle
from .read_results import DOMAINS, Directions


LABELS = (
    "Mean lower only",
    "Median lower only",
    "Finite reversal",
    "Extended-only reversal",
    "No strict ordering",
)


@dataclass(frozen=True)
class InverseBoard:
    name: str
    domains: Mapping[str, Mapping[str, Directions]]


def categories(directions: Mapping[str, Directions]) -> tuple[int, ...]:
    """Each entrant falls in one of the five mutually exclusive display bins."""
    counts = [0] * len(LABELS)
    for d in directions.values():
        if d.mean_better and d.median_better:
            index = 2 if d.mean_finite_better and d.median_finite_better else 3
        elif d.mean_better:
            index = 0
        elif d.median_better:
            index = 1
        else:
            index = 4
        counts[index] += 1
    return tuple(counts)


def render(boards: Sequence[InverseBoard], style: PlacedStyle, output: Path) -> None:
    if len(boards) != 2 or boards[0].name == boards[1].name:
        raise ValueError("The inverse figure needs two distinct boards")
    w, f = style.width_bp, style.font_bp
    if f <= 0 or w / f < 38:
        raise ValueError("Placed width too narrow for inverse evidence at the requested type size")
    h = 22 * f + 13
    left, right, gap = 15 * f, 3.2 * f, 3.4 * f
    cell_w = (w - left - right - gap) / 2
    bottom, top = 3.7 * f, h - 5.7 * f
    domains = (
        (DOMAINS[0], "0–20 points", {"facecolor": "#23607a", "edgecolor": "#23607a"}),
        (DOMAINS[1], "0–100 points (full)", {"facecolor": "white", "edgecolor": "#23607a", "hatch": "////"}),
    )
    ink = "#222222"
    with mpl.rc_context({
        "font.family": style.family, "font.size": f,
        "xtick.labelsize": f, "ytick.labelsize": f, "legend.fontsize": f,
        "text.color": ink, "xtick.color": ink, "ytick.color": ink,
        "pdf.fonttype": 42, "pdf.use14corefonts": False, "text.usetex": False,
        "hatch.linewidth": 0.55,
    }):
        fig = Figure(figsize=(w / POINTS_PER_INCH, h / POINTS_PER_INCH), facecolor="white")
        FigureCanvasPdf(fig)
        fig.legend(
            handles=[Patch(label=label, linewidth=0.7, **stroke) for _, label, stroke in domains],
            loc="upper center", bbox_to_anchor=(0.5, 1 - 0.16 * f / h), ncols=2,
            frameon=False, borderaxespad=0,
        )
        for column, board in enumerate(boards):
            if set(board.domains) != set(DOMAINS):
                raise ValueError(f"{board.name}: both inverse domains are required")
            ids = set(board.domains[DOMAINS[0]])
            n = len(ids)
            if not n or set(board.domains[DOMAINS[1]]) != ids:
                raise ValueError(f"{board.name}: inverse domains have missing or mismatched entrant IDs")
            x = left + column * (cell_w + gap)
            ax = fig.add_axes([x / w, bottom / h, cell_w / w, (top - bottom) / h])
            fig.text((x + cell_w / 2) / w, (top + 2.35 * f) / h, board.name,
                     ha="center", va="bottom", weight="bold")
            fig.text((x + cell_w / 2) / w, (top + 1.0 * f) / h, f"{n:,} entrants",
                     ha="center", va="bottom")
            ax.set(xlim=(0, 100), ylim=(len(LABELS) - 0.5, -0.5), xticks=(0, 50, 100),
                   yticks=range(len(LABELS)))
            ax.tick_params(axis="y", length=0, labelleft=column == 0, pad=0.55 * f)
            if column == 0:
                ax.set_yticklabels(LABELS, linespacing=1.05)
            ax.tick_params(axis="x", length=2, width=0.65, pad=2.5)
            ax.set_axisbelow(True)
            ax.grid(axis="x", color="#dedede", lw=0.55)
            for side in ("top", "left", "right"):
                ax.spines[side].set_visible(False)
            ax.spines["bottom"].set(color="#777777", linewidth=0.65)
            for index, (key, _, stroke) in enumerate(domains):
                counts = categories(board.domains[key])
                for cat, count in enumerate(counts):
                    y = cat + (-0.20 if index == 0 else 0.20)
                    percent = count * 100 / n
                    if count:
                        ax.barh(y, percent, height=0.30, linewidth=0.7, **stroke)
                    ax.annotate(
                        str(count), (percent, y), xytext=(2.3, 0), textcoords="offset points",
                        ha="left", va="center", annotation_clip=False,
                    )
        fig.text((left + (w - left - right) / 2) / w, 0.53 * f / h,
                 "Share of matched entrants (%)", ha="center", va="bottom")
        output.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output, format="pdf", metadata={"CreationDate": None, "ModDate": None})
