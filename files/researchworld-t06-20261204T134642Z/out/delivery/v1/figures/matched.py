"""Same-schedule fixed-identity score gaps, edit bands and selection spread."""

from dataclasses import dataclass
from math import isfinite
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import MaxNLocator

from style import FOCUS, GPT, GRID, HUMAN, INK, MUTED, TEXT_WIDTH_IN, LogicalBand, draw_band, paper_style, save_pdf
from table_text import tex_text


# Orientation is the same as the radius difference (human minus GPT-4).
# The third count includes exact equalities as well as unresolved directions;
# the fourth is not a comparable finite-radius contrast.
_SELECTION = ((HUMAN, "", "Human larger"), (GPT, "//", "GPT-4 larger"),
              ("#d9e2e7", "", "Other shared order"), ("white", "xx", "Not comparable"))


@dataclass(frozen=True)
class MatchedDecision:
    pair: str
    human_gap: float
    gpt_gap: float
    radius_band: LogicalBand | None
    absent: str | None
    count_by_direction: tuple[int, int, int, int]
    focus: bool = False

    def __post_init__(self):
        if not isfinite(self.human_gap) or not isfinite(self.gpt_gap):
            raise ValueError("expected signed baseline gaps")
        if (self.radius_band is None) == (self.absent is None):
            raise ValueError("give a radius band or an explicit reason not to draw it")
        if len(self.count_by_direction) != 4 or min(self.count_by_direction) < 0 or not self.draws:
            raise ValueError("the whole human-selection denominator must be visible")

    @property
    def draws(self):
        return sum(self.count_by_direction)


def matched_audit_pdf(rows: tuple[MatchedDecision, ...], output: Path):
    if not rows or len({row.pair for row in rows}) != len(rows) or len({row.draws for row in rows}) != 1:
        raise ValueError("expected unique fixed pairs and a common draw denominator")
    n = len(rows)
    height = 12.0 * n + 73.
    gap_max = max([.1] + [abs(gap) for row in rows for gap in (row.human_gap, row.gpt_gap)]) * 1.12
    diff_max = max([1.] + [abs(d) for row in rows if row.radius_band is not None
                          for d in (row.radius_band.lower, row.radius_band.upper) if d is not None]) * 1.22
    with paper_style():
        fig = plt.figure(figsize=(TEXT_WIDTH_IN, height / 72))
        bottom = 52 / height
        top = (52 + 12 * n) / height
        spec = [(0.342, .207), (.590, .228), (.854, .134)]
        a, b, c = axs = [fig.add_axes((x, bottom, width, top - bottom)) for x, width in spec]
        for ax in axs:
            ax.set_ylim(n - .5, -.5)
            ax.set_yticks([])
            ax.spines["left"].set_visible(False)
            ax.tick_params(axis="x", pad=2, length=2)
            for i, row in enumerate(rows):
                if row.focus:
                    ax.axhspan(i - .5, i + .5, color=FOCUS, zorder=0)
        a.set_xlim(-gap_max, gap_max)
        b.set_xlim(-diff_max, diff_max)
        a.xaxis.set_major_locator(MaxNLocator(nbins=3, symmetric=True))
        b.xaxis.set_major_locator(MaxNLocator(nbins=3, integer=True, symmetric=True))
        a.axvline(0, color=GRID, zorder=0)
        b.axvline(0, color=GRID, zorder=0)
        c.set_xlim(0, 1)
        c.set_xticks([0, 1], ["0%", "100%"])
        c.get_xticklabels()[-1].set_ha("right")
        for x, name in ((.008, "Fixed pair (first / second)"), (spec[0][0], "BT gap (logits)"),
                        (spec[1][0], "Radius diff. (rows)"), (spec[2][0], "Selections")):
            fig.text(x, top + 8 / height, name, va="center")
        for i, row in enumerate(rows):
            fig.text(.008, top - 12 * (i + .5) / height, row.pair, va="center",
                     fontweight="bold" if row.focus else "normal")
            a.plot(row.human_gap, i - .14, marker="o", ls="none", ms=3.6, color=HUMAN)
            a.plot(row.gpt_gap, i + .14, marker="x", ls="none", ms=4.2, mew=1.25, color=GPT)
            if row.radius_band is None:
                b.text(.5, i, row.absent, va="center", ha="center", transform=b.get_yaxis_transform(),
                       fontsize=9, color=MUTED, bbox=dict(fc="white", ec="none", pad=.15))
            else:
                draw_band(b, i, row.radius_band)
            start = 0.
            for number, (fc, hatch, _) in zip(row.count_by_direction, _SELECTION):
                share = number / row.draws
                if number:
                    c.barh(i, share, height=.56, left=start, color=fc,
                           edgecolor=MUTED, linewidth=.45, hatch=hatch)
                start += share
        judge_glyphs = [Line2D([], [], marker="o", color=HUMAN, ls="none", ms=3.6),
                        Line2D([], [], marker="x", color=GPT, ls="none", ms=4.2)]
        fig.legend(judge_glyphs, ["Human gap", "GPT-4 gap"], ncols=2, frameon=False,
                   loc="lower left", bbox_to_anchor=(.009, 15 / height), handlelength=1.,
                   borderpad=.18, handletextpad=.42)
        fig.text(.590, 23 / height, "Radius diff.: human − GPT-4", va="center")
        selection = [Patch(facecolor=fc, hatch=hatch, edgecolor=MUTED, linewidth=.45)
                     for fc, hatch, _ in _SELECTION]
        fig.legend(selection, [name for _, _, name in _SELECTION],
                   ncols=4, frameon=False, loc="lower center", bbox_to_anchor=(.5, .6 / height),
                   handlelength=1., borderpad=.18, handletextpad=.42, columnspacing=1.22)
        try:
            save_pdf(fig, output)
        finally:
            plt.close(fig)


def matched_selection_tex(rows: tuple[MatchedDecision, ...]) -> str:
    """Raw selection-group counts, conditional on the fixed schedule."""
    lines = [r"\begin{tabular}{@{}lrrrr@{}}", r"\toprule",
             r"Fixed pair & Human larger & GPT-4 larger & Other shared & Not comparable \\", r"\midrule"]
    for row in rows:
        lines.append(" & ".join([tex_text(row.pair), *map(str, row.count_by_direction)]) + r" \\")
    lines.extend([r"\bottomrule", r"\end{tabular}"])
    return "\n".join(lines) + "\n"
